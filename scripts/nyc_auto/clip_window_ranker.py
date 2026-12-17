#!/usr/bin/env python3
"""Clip-window ranker for Shorts — highlight heuristics + learned weights.

Fail-open: if sampling/model missing, falls back to mid-clip or random-safe start.
"""
from __future__ import annotations

import json
import math
import random
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[1]
_SCRIPTS = _REPO / "scripts"
for _p in (_HERE, _SCRIPTS, _REPO / "src"):
    if _p.is_dir() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from edit_decision_ledger import load_agent_cfg  # noqa: E402


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def load_model(repo: Path | None = None) -> dict[str, Any]:
    root = repo or _REPO
    cfg = load_agent_cfg(root)
    rel = ((cfg.get("paths") or {}).get("clip_window_model") or "data/edit_agent/models/clip_window_v1.json")
    path = Path(rel) if Path(rel).is_absolute() else root / rel
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_model(model: dict[str, Any], repo: Path | None = None) -> Path:
    root = repo or _REPO
    cfg = load_agent_cfg(root)
    rel = ((cfg.get("paths") or {}).get("clip_window_model") or "data/edit_agent/models/clip_window_v1.json")
    path = Path(rel) if Path(rel).is_absolute() else root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    model = dict(model)
    model["saved_at"] = datetime.now(timezone.utc).isoformat()
    path.write_text(json.dumps(model, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _probe_meta(path: Path) -> dict[str, Any]:
    import subprocess
    import shutil

    ffprobe = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
    try:
        r = subprocess.run(
            [
                ffprobe, "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "stream=width,height,r_frame_rate:format=duration",
                "-of", "json", str(path),
            ],
            capture_output=True, text=True, timeout=60, check=False,
        )
        data = json.loads(r.stdout or "{}")
        streams = data.get("streams") or [{}]
        st = streams[0] if streams else {}
        fmt = data.get("format") or {}
        w = int(st.get("width") or 0)
        h = int(st.get("height") or 0)
        dur = float(fmt.get("duration") or 0)
        fr = str(st.get("r_frame_rate") or "30/1")
        fps = 30.0
        if "/" in fr:
            a, b = fr.split("/", 1)
            try:
                fps = float(a) / max(float(b), 1e-6)
            except ValueError:
                pass
        orient = "portrait" if h > w * 1.05 else ("landscape" if w > h * 1.05 else "square")
        return {"duration": dur, "width": w, "height": h, "fps": fps, "orientation": orient}
    except Exception:
        return {"duration": 0.0, "width": 0, "height": 0, "fps": 30.0, "orientation": "landscape"}


def _window_features(start: float, duration_src: float, short_dur: float, seg_score: float) -> dict[str, float]:
    rel = start / max(duration_src, 1e-3)
    return {
        "rel_start": _clip(rel, 0.0, 1.0),
        "seg_score": _clip(float(seg_score), 0.0, 1.0),
        "early_bonus": 1.0 if rel < 0.25 else 0.0,
        "mid_bonus": 1.0 if 0.25 <= rel <= 0.75 else 0.0,
        "tail_penalty": 1.0 if rel > 0.85 else 0.0,
        "short_dur": float(short_dur),
    }


def score_window(feats: dict[str, float], model: dict[str, Any], cfg: dict[str, Any]) -> float:
    weights = (model.get("weights") or {}) if model else {}
    if not weights:
        # heuristic-only
        return (
            0.55 * feats.get("seg_score", 0.4)
            + 0.15 * feats.get("mid_bonus", 0)
            + 0.10 * feats.get("early_bonus", 0)
            - 0.20 * feats.get("tail_penalty", 0)
        )
    s = 0.0
    for k, w in weights.items():
        s += float(w) * float(feats.get(k, 0.0))
    hw = float((cfg.get("clip_window") or {}).get("heuristic_weight") or 0.65)
    mw = float((cfg.get("clip_window") or {}).get("model_weight") or 0.35)
    heur = (
        0.55 * feats.get("seg_score", 0.4)
        + 0.15 * feats.get("mid_bonus", 0)
        + 0.10 * feats.get("early_bonus", 0)
        - 0.20 * feats.get("tail_penalty", 0)
    )
    return hw * heur + mw * s


def candidate_windows(
    path: Path,
    short_dur: float,
    *,
    repo: Path | None = None,
    rng: random.Random | None = None,
    fast: bool = False,
) -> list[dict[str, Any]]:
    """Return ranked window candidates ``[{start, end, score, reason, features}]``.

    ``fast=True`` skips ffmpeg highlight sampling (anchors + model only).
    """
    root = repo or _REPO
    cfg = load_agent_cfg(root)
    model = load_model(root)
    meta = _probe_meta(path)
    dur = float(meta.get("duration") or 0.0)
    if dur < short_dur + 1.0:
        return []

    segs: list[dict[str, Any]] = []
    if not fast:
        try:
            from media_intel.highlight_heuristics import compute_highlight_segments

            segs = compute_highlight_segments(
                path,
                duration=dur,
                width=int(meta.get("width") or 0),
                height=int(meta.get("height") or 0),
                fps=float(meta.get("fps") or 30),
                orientation=str(meta.get("orientation") or "landscape"),
                likely_source_type="driving",
            ) or []
        except Exception:
            segs = []

    cands: list[dict[str, Any]] = []
    for seg in segs:
        s0 = float(seg.get("start_sec") or 0.0)
        s1 = float(seg.get("end_sec") or s0)
        # Align a short_dur window to cover the highlight peak
        mid = (s0 + s1) / 2.0
        start = _clip(mid - short_dur / 2.0, 0.5, max(0.5, dur - short_dur - 0.5))
        feats = _window_features(start, dur, short_dur, float(seg.get("score") or 0.5))
        sc = score_window(feats, model, cfg)
        cands.append(
            {
                "start": round(start, 2),
                "end": round(start + short_dur, 2),
                "score": round(sc, 4),
                "reason": str(seg.get("reason") or "highlight"),
                "features": feats,
            }
        )

    # Always include mid and 12% anchors as baselines
    for rel, reason in ((0.12, "anchor_12pct"), (0.5, "anchor_mid")):
        start = _clip(dur * rel, 0.5, max(0.5, dur - short_dur - 0.5))
        feats = _window_features(start, dur, short_dur, 0.42)
        sc = score_window(feats, model, cfg)
        cands.append(
            {
                "start": round(start, 2),
                "end": round(start + short_dur, 2),
                "score": round(sc, 4),
                "reason": reason,
                "features": feats,
            }
        )

    # Deduplicate near-identical starts
    cands.sort(key=lambda x: -float(x["score"]))
    kept: list[dict[str, Any]] = []
    for c in cands:
        if any(abs(float(c["start"]) - float(k["start"])) < 1.5 for k in kept):
            continue
        kept.append(c)
        if len(kept) >= 8:
            break
    if not kept and rng is not None:
        start = rng.uniform(0.5, max(0.5, dur - short_dur - 0.5))
        kept = [{"start": round(start, 2), "end": round(start + short_dur, 2),
                 "score": 0.3, "reason": "random_fallback", "features": {}}]
    return kept


def pick_best_window(
    path: Path,
    short_dur: float,
    *,
    repo: Path | None = None,
    rng: random.Random | None = None,
    fast: bool = False,
) -> tuple[float, dict[str, Any]]:
    """Return (start_sec, meta). Fail-open to mid/random."""
    cands = candidate_windows(path, short_dur, repo=repo, rng=rng, fast=fast)
    if cands:
        best = cands[0]
        return float(best["start"]), best
    meta = _probe_meta(path)
    dur = float(meta.get("duration") or 0.0)
    if dur >= short_dur + 1.0:
        start = _clip(dur * 0.12, 0.5, max(0.5, dur - short_dur - 0.5))
        return start, {"start": start, "reason": "failopen_12pct", "score": 0.25}
    if rng is not None and dur > short_dur:
        start = rng.uniform(0.5, max(0.5, dur - short_dur - 0.5))
        return start, {"start": start, "reason": "failopen_random", "score": 0.2}
    return 0.5, {"start": 0.5, "reason": "failopen_head", "score": 0.1}


def train_clip_window_model(
    outcomes: list[dict[str, Any]],
    decisions: list[dict[str, Any]],
    *,
    repo: Path | None = None,
) -> dict[str, Any]:
    """Lightweight weight fit from outcome-labeled Shorts decisions."""
    root = repo or _REPO
    cfg = load_agent_cfg(root)
    cw = cfg.get("clip_window") or {}
    min_rows = int(cw.get("min_train_rows") or 12)
    clamp = cw.get("weight_clamp") or [0.5, 1.6]
    lo, hi = float(clamp[0]), float(clamp[1])

    by_vid = {str(o.get("video_id")): o for o in outcomes if o.get("video_id")}
    rows: list[tuple[dict[str, float], float]] = []
    for d in decisions:
        if str(d.get("sku") or "") not in ("shorts_hook", "shorts_highlight"):
            continue
        vid = str(d.get("video_id") or "")
        oc = by_vid.get(vid)
        if not oc:
            continue
        label = str(oc.get("label") or "meh")
        y = 1.0 if label == "good" else (0.0 if label == "bad" else 0.45)
        feats = d.get("feature_snapshot") if isinstance(d.get("feature_snapshot"), dict) else {}
        if not feats:
            start = float(d.get("cut_start") or 0)
            dur_src = float(d.get("source_duration") or d.get("duration") or 15) * 4
            # approximate relative start if we only know cut
            feats = _window_features(start, max(dur_src, start + 15), float(d.get("duration") or 15), 0.5)
        rows.append((feats, y))  # type: ignore[arg-type]

    base = {
        "rel_start": 0.1,
        "seg_score": 0.55,
        "early_bonus": 0.12,
        "mid_bonus": 0.18,
        "tail_penalty": -0.25,
        "short_dur": 0.0,
    }
    if len(rows) < min_rows:
        return {
            "ranker_version": "clip_window_v1",
            "status": "keep_base_underpowered",
            "n_train": len(rows),
            "weights": base,
            "youtube_integration": False,
        }

    # Mean feature for good vs bad → scale base weights
    good_feats = [f for f, y in rows if y >= 0.9]
    bad_feats = [f for f, y in rows if y <= 0.1]
    weights = dict(base)
    keys = list(base.keys())
    for k in keys:
        if k == "short_dur":
            continue
        g = sum(float(f.get(k, 0)) for f in good_feats) / max(len(good_feats), 1)
        b = sum(float(f.get(k, 0)) for f in bad_feats) / max(len(bad_feats), 1)
        delta = g - b
        scale = _clip(1.0 + delta, lo, hi)
        weights[k] = round(float(base[k]) * scale, 4)

    return {
        "ranker_version": "clip_window_v1",
        "status": "fitted",
        "n_train": len(rows),
        "n_good": len(good_feats),
        "n_bad": len(bad_feats),
        "weights": weights,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "youtube_integration": False,
    }


def score_path_from_queues(path: str | Path, repo: Path | None = None) -> float:
    """Lookup best known score for a path across driving_value queues (0 if unknown)."""
    root = repo or _REPO
    cfg = load_agent_cfg(root)
    paths_cfg = cfg.get("paths") or {}
    target = str(Path(path))
    name = Path(path).name
    best = 0.0
    for key in ("long_queue", "shorts_queue", "rain_queue"):
        rel = paths_cfg.get(key)
        if not rel:
            continue
        qp = Path(rel) if Path(rel).is_absolute() else root / rel
        if not qp.is_file():
            continue
        try:
            data = json.loads(qp.read_text(encoding="utf-8"))
        except Exception:
            continue
        for it in data.get("items") or []:
            p = str(it.get("path") or "")
            if p == target or Path(p).name == name:
                best = max(best, float(it.get("score") or 0))
    return best
