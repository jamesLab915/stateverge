#!/usr/bin/env python3
"""Driving Value Engine v1 — train / score / export ranked queues (no upload).

Commands:
  catalog      scan driving + DJI pools (ffprobe; optional frames)
  score        multi-SKU scores
  train        calibrate ranker on train/val split
  eval         held-out report
  enrich       frame-sample high-score shortlist only
  export       write recommended_*_queue.json for publish pickers
  seed-labels  create labels.json stubs for human keep/reject
  all          catalog → score → train → score → eval → seed-labels → export

This engine never calls YouTube. Long-daily / hook-shorts *read* the exported
queues. LaunchAgent ``com.stateverge.driving_value_train`` refreshes daily 07:00.

Usage::

    .venv/bin/python3 scripts/nyc_auto/driving_value_engine_v1.py all --no-frames
    .venv/bin/python3 scripts/nyc_auto/driving_value_engine_v1.py enrich
    .venv/bin/python3 scripts/nyc_auto/driving_value_engine_v1.py export
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SCRIPT_DIR = Path(__file__).resolve().parent
_REPO = _SCRIPT_DIR.parents[1]
DEFAULT_CONFIG = _REPO / "config" / "driving_value_engine_v1.json"

TS_RE = re.compile(
    r"(?P<y>20\d{2})[_-]?(?P<m>\d{2})[_-]?(?P<d>\d{2})[_-]?(?P<h>\d{2})[_-]?(?P<mi>\d{2})[_-]?(?P<s>\d{2})?"
)
RAIN_RE = re.compile(r"(rain|rainy|wet|storm)", re.I)
NIGHT_RE = re.compile(r"(night|midnight|晚|夜)", re.I)


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def load_cfg(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def repo_path(cfg_path: str | Path, repo: Path) -> Path:
    p = Path(cfg_path)
    return p if p.is_absolute() else repo / p


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def write_json(path: Path, data: Any) -> None:
    ensure_parent(path)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def run(cmd: list[str], *, timeout: int | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, timeout=timeout, check=False)


# ----------------------------------------------------------------------------- discovery
def should_skip(name: str, cfg: dict[str, Any]) -> bool:
    low = name.lower()
    for p in cfg.get("skip_name_prefixes") or []:
        if name.startswith(p):
            return True
    for s in cfg.get("skip_name_suffixes") or []:
        if low.endswith(str(s).lower()):
            return True
    return False


def list_videos(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    exts = {str(x).lower() for x in cfg.get("video_exts") or [".mov", ".mp4", ".m4v"]}
    min_bytes = int(cfg.get("min_catalog_bytes") or 0)
    out: list[dict[str, Any]] = []
    seen_inode: set[tuple[int, int]] = set()
    for pool in cfg.get("source_pools") or []:
        name = str(pool.get("name") or "pool")
        recursive = bool(pool.get("recursive"))
        for d in pool.get("dirs") or []:
            root = Path(d)
            if not root.is_dir():
                log(f"  skip missing pool dir: {root}")
                continue
            it = root.rglob("*") if recursive else root.iterdir()
            for p in it:
                try:
                    if not p.is_file():
                        continue
                except OSError:
                    continue
                if should_skip(p.name, cfg):
                    continue
                if p.suffix.lower() not in exts:
                    continue
                try:
                    st = p.stat()
                except OSError:
                    continue
                if st.st_size < min_bytes:
                    continue
                key = (st.st_dev, st.st_ino)
                if key in seen_inode:
                    continue
                seen_inode.add(key)
                out.append(
                    {
                        "path": str(p.resolve()),
                        "pool": name,
                        "size_bytes": int(st.st_size),
                        "mtime": float(st.st_mtime),
                        "primary_skus": list(pool.get("primary_skus") or []),
                    }
                )
    out.sort(key=lambda x: (x["pool"], x["path"]))
    return out


def apply_limit(discovered: list[dict[str, Any]], limit: int | None) -> list[dict[str, Any]]:
    """Round-robin across pools so --limit does not starve driving vs DJI."""
    if not limit or limit <= 0 or len(discovered) <= limit:
        return discovered
    by_pool: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for d in discovered:
        by_pool[str(d.get("pool") or "pool")].append(d)
    pools = sorted(by_pool.keys())
    for p in pools:
        by_pool[p].sort(key=lambda x: x["path"])
    out: list[dict[str, Any]] = []
    idx = {p: 0 for p in pools}
    while len(out) < limit:
        progressed = False
        for p in pools:
            i = idx[p]
            if i < len(by_pool[p]):
                out.append(by_pool[p][i])
                idx[p] = i + 1
                progressed = True
                if len(out) >= limit:
                    break
        if not progressed:
            break
    return out


# ----------------------------------------------------------------------------- probes
def ffprobe_meta(path: Path, timeout: int) -> dict[str, Any]:
    r = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=r_frame_rate,codec_name,width,height,bit_rate,pix_fmt",
            "-show_entries",
            "format=duration,size",
            "-of",
            "json",
            str(path),
        ],
        timeout=timeout,
    )
    out: dict[str, Any] = {
        "fps": 0.0,
        "duration_sec": 0.0,
        "width": 0,
        "height": 0,
        "codec": "",
        "pix_fmt": "",
        "bitrate": 0,
        "probe_ok": False,
    }
    if r.returncode != 0:
        return out
    try:
        data = json.loads((r.stdout or b"{}").decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        return out
    st = (data.get("streams") or [{}])[0]
    fmt = data.get("format") or {}
    fr = str(st.get("r_frame_rate") or "0/1")
    try:
        a, b = fr.split("/", 1)
        out["fps"] = float(a) / float(b) if float(b) else 0.0
    except ValueError:
        pass
    try:
        out["duration_sec"] = float(fmt.get("duration") or 0)
    except (TypeError, ValueError):
        pass
    try:
        out["width"] = int(st.get("width") or 0)
        out["height"] = int(st.get("height") or 0)
    except (TypeError, ValueError):
        pass
    out["codec"] = str(st.get("codec_name") or "")
    out["pix_fmt"] = str(st.get("pix_fmt") or "")
    try:
        out["bitrate"] = int(st.get("bit_rate") or fmt.get("bit_rate") or 0)
    except (TypeError, ValueError):
        pass
    out["probe_ok"] = out["duration_sec"] > 0 and out["width"] > 0
    return out


def sample_frame_stats(path: Path, duration: float, cfg: dict[str, Any]) -> dict[str, Any] | None:
    fs = cfg.get("frame_sample") or {}
    if not fs.get("enabled", True):
        return None
    gb = path.stat().st_size / (1024**3)
    if gb > float(fs.get("skip_if_gb_over") or 45):
        return {"skipped": True, "reason": "file_too_large_for_frame_sample", "gb": round(gb, 2)}
    if duration <= 0.5:
        return None
    n = min(int(fs.get("max_frames") or 12), max(6, int(duration / 8) + 1))
    fps_v = max(0.05, min(1.5, float(n) / float(duration)))
    w = int(fs.get("scale_w") or 160)
    h = int(fs.get("scale_h") or 90)
    timeout = int(fs.get("timeout_sec") or 180)
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-threads",
        "1",
        "-i",
        str(path),
        "-an",
        "-vf",
        f"fps={fps_v:.6f},scale={w}:{h}:flags=fast_bilinear,format=gray",
        "-frames:v",
        str(n),
        "-f",
        "rawvideo",
        "-",
    ]
    try:
        r = run(cmd, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"skipped": True, "reason": "ffmpeg_timeout"}
    if r.returncode != 0 or not r.stdout:
        return {"skipped": True, "reason": "ffmpeg_fail"}
    frame_sz = w * h
    raw = r.stdout
    n_frames = len(raw) // frame_sz
    if n_frames < 4:
        return {"skipped": True, "reason": "too_few_frames"}
    means: list[float] = []
    top_ratios: list[float] = []
    for i in range(n_frames):
        chunk = raw[i * frame_sz : (i + 1) * frame_sz]
        vals = list(chunk)
        mean = sum(vals) / len(vals)
        top_h = max(1, h // 3)
        top = vals[: w * top_h]
        top_mean = sum(top) / len(top)
        means.append(mean)
        top_ratios.append((top_mean + 1e-3) / (mean + 1e-3))
    deltas = [abs(means[i] - means[i - 1]) for i in range(1, len(means))]
    return {
        "n_frames": n_frames,
        "mean_luma": round(statistics.fmean(means), 3),
        "luma_std": round(statistics.pstdev(means) if len(means) > 1 else 0.0, 3),
        "motion_proxy": round(statistics.fmean(deltas) if deltas else 0.0, 3),
        "skyline_proxy": round(statistics.fmean(top_ratios), 4),
        "low_luma": statistics.fmean(means) < 70,
        "high_motion": (statistics.fmean(deltas) if deltas else 0) > 18,
        "stable": (statistics.fmean(deltas) if deltas else 0) < 8,
    }


# ----------------------------------------------------------------------------- features
def parse_capture_hour(path: str, mtime: float) -> tuple[int | None, str]:
    m = TS_RE.search(Path(path).name)
    if m:
        try:
            return int(m.group("h")), "filename"
        except (TypeError, ValueError):
            pass
    try:
        return datetime.fromtimestamp(mtime).hour, "mtime"
    except Exception:
        return None, "none"


def time_bucket(hour: int | None, buckets: dict[str, list[int]]) -> str:
    if hour is None:
        return "unknown"
    for name, rng in buckets.items():
        if len(rng) != 2:
            continue
        a, b = int(rng[0]), int(rng[1])
        if a <= b:
            if a <= hour < b:
                return name
        else:  # wraps midnight
            if hour >= a or hour < b:
                return name
    return "unknown"


def asset_id(path: str) -> str:
    return hashlib.sha1(path.encode("utf-8", errors="replace")).hexdigest()[:16]


def build_feature_row(
    disc: dict[str, Any],
    meta: dict[str, Any],
    frame: dict[str, Any] | None,
    cfg: dict[str, Any],
) -> dict[str, Any]:
    path = disc["path"]
    hour, hour_src = parse_capture_hour(path, float(disc["mtime"]))
    bucket = time_bucket(hour, cfg.get("time_of_day_buckets") or {})
    w = int(meta.get("width") or 0)
    h = int(meta.get("height") or 0)
    dur = float(meta.get("duration_sec") or 0)
    gb = float(disc["size_bytes"]) / (1024**3)
    name = Path(path).name
    rain = bool(RAIN_RE.search(name))
    night_name = bool(NIGHT_RE.search(name))
    orientation = "landscape" if w >= h and w > 0 else ("portrait" if h > w else "unknown")
    row: dict[str, Any] = {
        "id": asset_id(path),
        "path": path,
        "pool": disc["pool"],
        "primary_skus": disc.get("primary_skus") or [],
        "size_bytes": disc["size_bytes"],
        "size_gb": round(gb, 3),
        "mtime": disc["mtime"],
        "duration_sec": round(dur, 3),
        "width": w,
        "height": h,
        "fps": round(float(meta.get("fps") or 0), 3),
        "codec": meta.get("codec") or "",
        "orientation": orientation,
        "capture_hour": hour,
        "capture_hour_source": hour_src,
        "time_bucket": bucket,
        "rain_name_hint": rain,
        "night_name_hint": night_name or bucket == "night",
        "probe_ok": bool(meta.get("probe_ok")),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if frame:
        row["frame"] = frame
    return row


# ----------------------------------------------------------------------------- scoring
def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def score_long(row: dict[str, Any], cfg: dict[str, Any], weights: dict[str, float]) -> dict[str, Any]:
    sku = (cfg.get("skus") or {}).get("long_ambient") or {}
    dur = float(row.get("duration_sec") or 0)
    gb = float(row.get("size_gb") or 0)
    fps = float(row.get("fps") or 0)
    w = int(row.get("width") or 0)
    h = int(row.get("height") or 0)
    parts: dict[str, float] = {}
    min_d = float(sku.get("min_duration_sec") or 900)
    max_d = float(sku.get("max_duration_sec") or 7200)
    prefer_d = float(sku.get("prefer_max_duration_sec") or 2700)
    if dur < min_d or dur > max_d:
        parts["duration_fit"] = 0.0
    elif dur <= prefer_d:
        parts["duration_fit"] = float(weights.get("duration_fit") or 28)
    else:
        # soft decay between prefer and max
        t = (dur - prefer_d) / max(max_d - prefer_d, 1)
        parts["duration_fit"] = float(weights.get("duration_fit") or 28) * (1.0 - 0.55 * t)
    min_side = min(w, h)
    if min_side >= 2160:
        parts["resolution"] = float(weights.get("resolution") or 16)
    elif min_side >= 1080:
        parts["resolution"] = float(weights.get("resolution") or 16) * 0.75
    elif min_side >= 720:
        parts["resolution"] = float(weights.get("resolution") or 16) * 0.4
    else:
        parts["resolution"] = 0.0
    prefer_fps = float(sku.get("prefer_max_fps") or 60)
    prefer_gb = float(sku.get("prefer_max_gb") or 20)
    enc = float(weights.get("encode_friendly") or 18)
    if 0 < fps <= prefer_fps and gb <= prefer_gb:
        parts["encode_friendly"] = enc
    elif fps <= prefer_fps * 1.2 and gb <= prefer_gb * 1.5:
        parts["encode_friendly"] = enc * 0.55
    else:
        parts["encode_friendly"] = enc * 0.2
    bucket = str(row.get("time_bucket") or "")
    premium = set(cfg.get("premium_buckets_long") or [])
    parts["time_of_day_premium"] = float(weights.get("time_of_day_premium") or 14) if bucket in premium else float(weights.get("time_of_day_premium") or 14) * 0.35
    atm = 0.0
    if row.get("night_name_hint") or row.get("rain_name_hint") or bucket in {"night", "golden", "dawn"}:
        atm = float(weights.get("atmosphere_bonus") or 12)
    elif bucket in {"evening", "morning"}:
        atm = float(weights.get("atmosphere_bonus") or 12) * 0.5
    parts["atmosphere_bonus"] = atm
    fr = row.get("frame") or {}
    if fr.get("stable"):
        parts["visual_stability"] = float(weights.get("visual_stability") or 10)
    elif fr.get("skipped"):
        parts["visual_stability"] = float(weights.get("visual_stability") or 10) * 0.4
    else:
        parts["visual_stability"] = float(weights.get("visual_stability") or 10) * 0.6
    # fresher mtime → higher
    age_days = max(0.0, (datetime.now().timestamp() - float(row.get("mtime") or 0)) / 86400.0)
    parts["freshness"] = float(weights.get("freshness") or 8) * _clip(1.0 - age_days / 90.0, 0.15, 1.0)
    pen = 0.0
    if gb > 40 or dur > 5400:
        pen = float(weights.get("penalty_tiny_or_huge") or -20)
    elif gb < 0.05:
        pen = float(weights.get("penalty_tiny_or_huge") or -20)
    parts["penalty_tiny_or_huge"] = pen
    if sku.get("require_landscape") and row.get("orientation") != "landscape":
        total = 0.0
        eligible = False
    else:
        total = sum(parts.values())
        eligible = dur >= min_d and dur <= max_d and row.get("probe_ok", False)
    return {"sku": "long_ambient", "score": round(total, 3), "eligible": eligible, "parts": {k: round(v, 3) for k, v in parts.items()}}


def score_shorts(row: dict[str, Any], cfg: dict[str, Any], weights: dict[str, float]) -> dict[str, Any]:
    sku = (cfg.get("skus") or {}).get("shorts_hook") or {}
    dur = float(row.get("duration_sec") or 0)
    gb = float(row.get("size_gb") or 0)
    w = int(row.get("width") or 0)
    h = int(row.get("height") or 0)
    parts: dict[str, float] = {}
    min_d = float(sku.get("min_duration_sec") or 20)
    if dur >= min_d:
        parts["duration_usable"] = float(weights.get("duration_usable") or 18)
    else:
        parts["duration_usable"] = 0.0
    min_side = min(w, h)
    parts["resolution"] = float(weights.get("resolution") or 14) * (
        1.0 if min_side >= 1080 else 0.55 if min_side >= 720 else 0.2
    )
    bucket = str(row.get("time_bucket") or "")
    nightish = bool(row.get("night_name_hint") or row.get("rain_name_hint") or bucket in {"night", "evening"})
    parts["night_or_rain"] = float(weights.get("night_or_rain") or 16) if nightish else float(weights.get("night_or_rain") or 16) * 0.25
    fr = row.get("frame") or {}
    if fr.get("high_motion") or fr.get("motion_proxy", 0) > 10:
        parts["motion_energy"] = float(weights.get("motion_energy") or 12)
    elif fr.get("skipped"):
        parts["motion_energy"] = float(weights.get("motion_energy") or 12) * 0.45
    else:
        parts["motion_energy"] = float(weights.get("motion_energy") or 12) * 0.65
    age_days = max(0.0, (datetime.now().timestamp() - float(row.get("mtime") or 0)) / 86400.0)
    parts["freshness"] = float(weights.get("freshness") or 10) * _clip(1.0 - age_days / 60.0, 0.2, 1.0)
    parts["size_not_absurd"] = float(weights.get("size_not_absurd") or 10) if gb <= 25 else float(weights.get("size_not_absurd") or 10) * 0.3
    parts["morning_commute"] = float(weights.get("morning_commute") or 8) if bucket in {"dawn", "morning"} else 0.0
    total = sum(parts.values())
    eligible = dur >= min_d and bool(row.get("probe_ok"))
    return {"sku": "shorts_hook", "score": round(total, 3), "eligible": eligible, "parts": {k: round(v, 3) for k, v in parts.items()}}


def score_rain_night(row: dict[str, Any], cfg: dict[str, Any], weights: dict[str, float]) -> dict[str, Any]:
    sku = (cfg.get("skus") or {}).get("rain_night") or {}
    dur = float(row.get("duration_sec") or 0)
    w = int(row.get("width") or 0)
    h = int(row.get("height") or 0)
    gb = float(row.get("size_gb") or 0)
    parts: dict[str, float] = {}
    bucket = str(row.get("time_bucket") or "")
    match = bool(row.get("rain_name_hint") or row.get("night_name_hint") or bucket in {"night", "evening"})
    parts["name_or_hour_match"] = float(weights.get("name_or_hour_match") or 40) if match else 0.0
    min_d = float(sku.get("min_duration_sec") or 60)
    parts["duration_usable"] = float(weights.get("duration_usable") or 20) if dur >= min_d else 0.0
    min_side = min(w, h)
    parts["resolution"] = float(weights.get("resolution") or 15) * (1.0 if min_side >= 1080 else 0.5)
    fr = row.get("frame") or {}
    if fr.get("low_luma") or (isinstance(fr.get("mean_luma"), (int, float)) and float(fr["mean_luma"]) < 75):
        parts["low_luma"] = float(weights.get("low_luma") or 12)
    else:
        parts["low_luma"] = 0.0
    age_days = max(0.0, (datetime.now().timestamp() - float(row.get("mtime") or 0)) / 86400.0)
    parts["freshness"] = float(weights.get("freshness") or 10) * _clip(1.0 - age_days / 90.0, 0.2, 1.0)
    prefer_gb = 20.0
    parts["encode_friendly"] = float(weights.get("encode_friendly") or 10) if gb <= prefer_gb else float(weights.get("encode_friendly") or 10) * 0.4
    total = sum(parts.values())
    eligible = match and dur >= min_d and bool(row.get("probe_ok"))
    return {"sku": "rain_night", "score": round(total, 3), "eligible": eligible, "parts": {k: round(v, 3) for k, v in parts.items()}}


def score_row(row: dict[str, Any], cfg: dict[str, Any], weight_set: dict[str, dict[str, float]] | None = None) -> dict[str, Any]:
    w = weight_set or (cfg.get("scoring_weights") or {})
    scores = {
        "long_ambient": score_long(row, cfg, w.get("long_ambient") or {}),
        "shorts_hook": score_shorts(row, cfg, w.get("shorts_hook") or {}),
        "rain_night": score_rain_night(row, cfg, w.get("rain_night") or {}),
    }
    best = max(scores.values(), key=lambda s: (s["eligible"], s["score"]))
    return {
        "id": row["id"],
        "path": row["path"],
        "pool": row["pool"],
        "duration_sec": row.get("duration_sec"),
        "time_bucket": row.get("time_bucket"),
        "best_sku": best["sku"],
        "best_score": best["score"],
        "scores": scores,
    }


# ----------------------------------------------------------------------------- train (calibrate)
def _outcome_label_map(cfg: dict[str, Any], repo: Path) -> dict[str, float]:
    """Map source id/path → [0,1] from edit_agent outcomes / labels.json (prefer real outcomes)."""
    out: dict[str, float] = {}
    labels_path = repo_path(cfg.get("labels_path") or "data/driving_value/labels.json", repo)
    labels = load_json(labels_path, {})
    lab = labels.get("labels") if isinstance(labels.get("labels"), dict) else {}
    for key, row in lab.items():
        if not isinstance(row, dict):
            continue
        ol = str(row.get("outcome_label") or "").lower()
        if ol == "good" or row.get("keep") is True:
            y = 1.0
        elif ol == "bad" or row.get("reject") is True:
            y = 0.0
        elif ol == "meh":
            y = 0.45
        else:
            continue
        out[str(key)] = y
        if row.get("path"):
            out[str(row["path"])] = y
            out[Path(str(row["path"])).name] = y
    # outcomes.jsonl as secondary
    oc_path = repo / "data" / "edit_agent" / "outcomes.jsonl"
    if oc_path.is_file():
        try:
            for line in oc_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    o = json.loads(line)
                except json.JSONDecodeError:
                    continue
                ol = str(o.get("label") or "").lower()
                y = 1.0 if ol == "good" else (0.0 if ol == "bad" else 0.45)
                if o.get("source_path"):
                    out[str(o["source_path"])] = y
                    out[Path(str(o["source_path"])).name] = y
        except OSError:
            pass
    return out


def proxy_label(
    row: dict[str, Any],
    sku: str,
    cfg: dict[str, Any],
    *,
    outcome_map: dict[str, float] | None = None,
) -> float:
    """Label in [0,1]: prefer YouTube outcome labels, else eligibility heuristic."""
    if outcome_map:
        for key in (row.get("id"), row.get("path"), Path(str(row.get("path") or "")).name):
            if key and key in outcome_map:
                return float(outcome_map[key])
    sc = score_row(row, cfg)["scores"][sku]
    if not sc["eligible"]:
        return 0.0
    ceilings = {"long_ambient": 100.0, "shorts_hook": 90.0, "rain_night": 100.0}
    return _clip(float(sc["score"]) / ceilings.get(sku, 100.0), 0.0, 1.0)


def split_dataset(rows: list[dict[str, Any]], val_ratio: float, seed: int) -> dict[str, list[str]]:
    ids = sorted(r["id"] for r in rows if r.get("probe_ok"))
    # deterministic shuffle
    ranked = sorted(ids, key=lambda i: hashlib.sha1(f"{seed}:{i}".encode()).hexdigest())
    n_val = max(1, int(len(ranked) * val_ratio)) if ranked else 0
    val = set(ranked[:n_val])
    train = [i for i in ranked if i not in val]
    return {"train_ids": train, "val_ids": sorted(val), "seed": seed, "val_ratio": val_ratio}


def calibrate_weights(
    rows: list[dict[str, Any]],
    train_ids: set[str],
    cfg: dict[str, Any],
    *,
    outcome_map: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Scale each SKU's weight vector so train mean score of eligible ≈ target.

    When outcome labels exist, blend toward higher scores for good outcomes
    (raise target) and lower for bad (drop target).
    """
    base = json.loads(json.dumps(cfg.get("scoring_weights") or {}))
    targets = {"long_ambient": 72.0, "shorts_hook": 65.0, "rain_night": 70.0}
    train_rows = [r for r in rows if r["id"] in train_ids]
    calibrated: dict[str, Any] = {}
    notes: dict[str, Any] = {}
    om = outcome_map or {}
    for sku, weights in base.items():
        scores = []
        labeled = []
        for r in train_rows:
            s = score_row(r, cfg, {sku: weights})["scores"][sku]
            if s["eligible"]:
                scores.append(s["score"])
                y = proxy_label(r, sku, cfg, outcome_map=om)
                # only count as "real" if present in outcome map
                keyed = False
                for key in (r.get("id"), r.get("path"), Path(str(r.get("path") or "")).name):
                    if key and key in om:
                        keyed = True
                        break
                if keyed:
                    labeled.append((s["score"], y))
        if len(scores) < int((cfg.get("train") or {}).get("min_labeled_proxy") or 30):
            calibrated[sku] = weights
            notes[sku] = {"status": "keep_base", "n_eligible": len(scores), "n_outcomes": len(labeled)}
            continue
        mean_s = statistics.fmean(scores)
        target = targets.get(sku, 70.0)
        if labeled:
            # shift target by outcome mean (good→higher, bad→lower)
            y_mean = statistics.fmean(y for _, y in labeled)
            target = _clip(target * (0.85 + 0.3 * y_mean), 55.0, 85.0)
        scale = _clip(target / max(mean_s, 1e-3), 0.6, 1.4)
        calibrated[sku] = {k: round(float(v) * scale, 4) for k, v in weights.items()}
        notes[sku] = {
            "status": "scaled_with_outcomes" if labeled else "scaled",
            "n_eligible": len(scores),
            "n_outcomes": len(labeled),
            "mean_score": round(mean_s, 3),
            "target": round(target, 3),
            "scale": round(scale, 4),
        }
    return {
        "ranker_version": (cfg.get("train") or {}).get("ranker_version") or "heuristic_calibrated_v1",
        "calibrated_at": datetime.now(timezone.utc).isoformat(),
        "weights": calibrated,
        "notes": notes,
        "youtube_integration": False,
        "phase": "train_offline",
        "outcome_labels_used": sum(1 for _ in om),
    }


def eval_ranker(
    rows: list[dict[str, Any]],
    val_ids: set[str],
    cfg: dict[str, Any],
    model: dict[str, Any],
) -> dict[str, Any]:
    weights = model.get("weights") or cfg.get("scoring_weights")
    val_rows = [r for r in rows if r["id"] in val_ids]
    by_sku: dict[str, Any] = {}
    for sku in ("long_ambient", "shorts_hook", "rain_night"):
        scored = []
        for r in val_rows:
            s = score_row(r, cfg, weights)["scores"][sku]
            scored.append(
                {
                    "id": r["id"],
                    "path": r["path"],
                    "score": s["score"],
                    "eligible": s["eligible"],
                    "proxy_label": proxy_label(r, sku, cfg),
                }
            )
        scored.sort(key=lambda x: x["score"], reverse=True)
        eligible = [x for x in scored if x["eligible"]]
        by_sku[sku] = {
            "n_val": len(scored),
            "n_eligible": len(eligible),
            "top10": scored[:10],
            "mean_eligible_score": round(statistics.fmean([x["score"] for x in eligible]), 3) if eligible else 0.0,
        }
    return {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "n_val": len(val_rows),
        "by_sku": by_sku,
        "phase": "train_offline",
        "youtube_integration": False,
    }


# ----------------------------------------------------------------------------- commands
def cmd_catalog(cfg: dict[str, Any], repo: Path, *, limit: int | None, no_frames: bool, dry_run: bool) -> int:
    cache_path = repo_path(cfg["catalog_cache_path"], repo)
    features_path = repo_path(cfg["features_path"], repo)
    cache = load_json(cache_path, {"version": 1, "items": {}})
    items: dict[str, Any] = cache.get("items") if isinstance(cache.get("items"), dict) else {}
    discovered = apply_limit(list_videos(cfg), limit)
    log(f"catalog set: {len(discovered)} videos (limit={limit})")
    if dry_run:
        for d in discovered[:15]:
            log(f"  DRY {d['pool']} {d['size_bytes']/1e9:.2f}GB {d['path']}")
        log(f"dry-run: would probe up to {len(discovered)} files")
        return 0

    timeout = int(cfg.get("ffprobe_timeout_sec") or 90)
    rows: list[dict[str, Any]] = []
    refreshed = 0
    reused = 0
    for i, disc in enumerate(discovered, 1):
        path = disc["path"]
        key = path
        prev = items.get(key) if isinstance(items.get(key), dict) else None
        sig = f"{disc['size_bytes']}:{int(disc['mtime'])}"
        need = True
        if prev and prev.get("sig") == sig and prev.get("feature"):
            need = False
            if no_frames and prev["feature"].get("frame") and not prev["feature"]["frame"].get("skipped"):
                # keep existing frames
                pass
        if not need:
            rows.append(prev["feature"])
            reused += 1
        else:
            p = Path(path)
            log(f"[{i}/{len(discovered)}] probe {p.name}")
            meta = ffprobe_meta(p, timeout)
            frame = None
            if not no_frames and meta.get("probe_ok"):
                frame = sample_frame_stats(p, float(meta.get("duration_sec") or 0), cfg)
            row = build_feature_row(disc, meta, frame, cfg)
            items[key] = {"sig": sig, "feature": row}
            rows.append(row)
            refreshed += 1
        if i % 25 == 0:
            write_json(cache_path, {"version": 1, "updated_at": datetime.now(timezone.utc).isoformat(), "items": items})

    write_json(cache_path, {"version": 1, "updated_at": datetime.now(timezone.utc).isoformat(), "items": items})
    ensure_parent(features_path)
    with features_path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    log(f"catalog done: refreshed={refreshed} reused={reused} → {features_path}")
    return 0


def load_features(cfg: dict[str, Any], repo: Path) -> list[dict[str, Any]]:
    path = repo_path(cfg["features_path"], repo)
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def cmd_score(cfg: dict[str, Any], repo: Path, *, model: dict[str, Any] | None = None) -> int:
    rows = load_features(cfg, repo)
    if not rows:
        log("ERROR: no features; run catalog first")
        return 2
    weights = None
    if model and model.get("weights"):
        weights = model["weights"]
    scored = [score_row(r, cfg, weights) for r in rows]
    scored.sort(key=lambda x: x["best_score"], reverse=True)
    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "phase": "train_offline",
        "youtube_integration": False,
        "n": len(scored),
        "items": scored,
    }
    path = repo_path(cfg["scores_path"], repo)
    write_json(path, out)
    log(f"scored {len(scored)} → {path}")
    for sku in ("long_ambient", "shorts_hook", "rain_night"):
        top = sorted(
            [x for x in scored if x["scores"][sku]["eligible"]],
            key=lambda x: x["scores"][sku]["score"],
            reverse=True,
        )[:5]
        log(f"  top {sku}:")
        for t in top:
            log(f"    {t['scores'][sku]['score']:6.1f}  {Path(t['path']).name}")
    return 0


def cmd_train(cfg: dict[str, Any], repo: Path) -> int:
    rows = load_features(cfg, repo)
    if not rows:
        log("ERROR: no features; run catalog first")
        return 2
    train_cfg = cfg.get("train") or {}
    split = split_dataset(rows, float(train_cfg.get("val_ratio") or 0.15), int(train_cfg.get("seed") or 42))
    write_json(repo_path(cfg["dataset_split_path"], repo), split)
    outcome_map = _outcome_label_map(cfg, repo)
    if outcome_map:
        log(f"train: using {len(outcome_map)} outcome/label keys")
    model = calibrate_weights(rows, set(split["train_ids"]), cfg, outcome_map=outcome_map)
    model_path = repo_path(cfg["model_path"], repo)
    write_json(model_path, model)
    # copy artifact to deliverables train dir
    art = Path(cfg.get("train_artifacts_dir") or "/Volumes/SV_CACHE/deliverables/driving_value/train")
    try:
        art.mkdir(parents=True, exist_ok=True)
        write_json(art / "sku_ranker_v1.json", model)
    except OSError as e:
        log(f"WARN: could not write deliverables copy: {e}")
    log(f"trained ranker → {model_path}")
    for sku, note in (model.get("notes") or {}).items():
        log(f"  {sku}: {note}")
    return 0


def cmd_eval(cfg: dict[str, Any], repo: Path) -> int:
    rows = load_features(cfg, repo)
    model = load_json(repo_path(cfg["model_path"], repo), {})
    split = load_json(repo_path(cfg["dataset_split_path"], repo), {})
    if not rows or not model:
        log("ERROR: need features + model; run catalog/train first")
        return 2
    val_ids = set(split.get("val_ids") or [])
    if not val_ids:
        # fallback: eval on all
        val_ids = {r["id"] for r in rows}
    report = eval_ranker(rows, val_ids, cfg, model)
    write_json(repo_path(cfg["eval_path"], repo), report)
    # summary
    scores = load_json(repo_path(cfg["scores_path"], repo), {})
    summary = {
        "phase": "train_offline",
        "youtube_integration": False,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "n_features": len(rows),
        "n_probe_ok": sum(1 for r in rows if r.get("probe_ok")),
        "pools": {},
        "eval": {k: {"n_eligible": v.get("n_eligible"), "mean_eligible_score": v.get("mean_eligible_score")} for k, v in (report.get("by_sku") or {}).items()},
        "model_notes": (model.get("notes") or {}),
        "next_phase": "queues exported for long-daily picker; engine still does not upload",
    }
    from collections import Counter

    c = Counter(r.get("pool") for r in rows)
    summary["pools"] = dict(c)
    write_json(repo_path(cfg["summary_path"], repo), summary)
    art = Path(cfg.get("train_artifacts_dir") or "/Volumes/SV_CACHE/deliverables/driving_value/train")
    try:
        art.mkdir(parents=True, exist_ok=True)
        write_json(art / "summary.json", summary)
        write_json(art / "eval_report.json", report)
    except OSError as e:
        log(f"WARN: deliverables copy failed: {e}")
    log(f"eval → {repo_path(cfg['eval_path'], repo)}")
    log(json.dumps(summary["eval"], ensure_ascii=False))
    return 0


def _load_used_paths(cfg: dict[str, Any], repo: Path) -> set[str]:
    used: set[str] = set()
    for rel in cfg.get("used_sources_paths") or []:
        data = load_json(repo_path(rel, repo), {})
        if isinstance(data, list):
            used.update(str(x) for x in data)
        elif isinstance(data, dict):
            for k in ("used", "paths", "items", "sources"):
                v = data.get(k)
                if isinstance(v, list):
                    for x in v:
                        if isinstance(x, str):
                            used.add(x)
                        elif isinstance(x, dict) and x.get("path"):
                            used.add(str(x["path"]))
            # nyc_long_daily used_sources.json is often a bare list written as JSON array
            # already handled; also accept {"used_sources": [...]}
            for k, v in data.items():
                if isinstance(v, list) and k.endswith("sources"):
                    for x in v:
                        if isinstance(x, str):
                            used.add(x)
    return used


def _is_used(path: str, used: set[str]) -> bool:
    if path in used or Path(path).name in used:
        return True
    try:
        return str(Path(path).resolve()) in used
    except OSError:
        return False


def cmd_export(cfg: dict[str, Any], repo: Path) -> int:
    """Export ranked queues for publish pickers (no YouTube upload)."""
    scores = load_json(repo_path(cfg["scores_path"], repo), {})
    items = scores.get("items") if isinstance(scores, dict) else None
    if not isinstance(items, list) or not items:
        log("ERROR: no scores; run score first")
        return 2
    used = _load_used_paths(cfg, repo)
    labels = load_json(repo_path(cfg.get("labels_path") or "data/driving_value/labels.json", repo), {})
    label_map = labels.get("labels") if isinstance(labels.get("labels"), dict) else {}

    def export_sku(sku: str, out_key: str, top_n: int = 60, *, prefer_pools: set[str] | None = None) -> Path:
        ranked = []
        for it in items:
            sc = (it.get("scores") or {}).get(sku) or {}
            if not sc.get("eligible"):
                continue
            path = str(it.get("path") or "")
            if not path or _is_used(path, used):
                continue
            pool = str(it.get("pool") or "")
            if prefer_pools and pool not in prefer_pools:
                continue
            lab = label_map.get(it.get("id") or "") or label_map.get(path) or {}
            if isinstance(lab, dict) and lab.get("reject"):
                continue
            bonus = 0.0
            if isinstance(lab, dict) and lab.get("keep"):
                bonus = 8.0
            ranked.append(
                {
                    "id": it.get("id"),
                    "path": path,
                    "pool": pool,
                    "score": round(float(sc.get("score") or 0) + bonus, 3),
                    "duration_sec": it.get("duration_sec"),
                    "time_bucket": it.get("time_bucket"),
                    "label": lab if isinstance(lab, dict) else {},
                }
            )
        ranked.sort(key=lambda x: x["score"], reverse=True)
        ranked = ranked[:top_n]
        payload = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "sku": sku,
            "youtube_integration": False,
            "n": len(ranked),
            "items": ranked,
        }
        path = repo_path(cfg[out_key], repo)
        write_json(path, payload)
        art = Path(cfg.get("train_artifacts_dir") or "/Volumes/SV_CACHE/deliverables/driving_value/train")
        try:
            art.mkdir(parents=True, exist_ok=True)
            write_json(art / Path(cfg[out_key]).name, payload)
        except OSError as e:
            log(f"WARN: deliverables queue copy failed: {e}")
        log(f"export {sku}: {len(ranked)} → {path}")
        if ranked:
            log(f"  #1 {ranked[0]['score']} {Path(ranked[0]['path']).name}")
        return path

    export_sku("long_ambient", "long_queue_path", prefer_pools={"dji"})
    export_sku("shorts_hook", "shorts_queue_path", top_n=120, prefer_pools={"dji"})
    export_sku("rain_night", "rain_queue_path", prefer_pools={"dji"})
    return 0


def cmd_seed_labels(cfg: dict[str, Any], repo: Path) -> int:
    """Create/update labels.json with top candidates (keep=null for human fill)."""
    scores = load_json(repo_path(cfg["scores_path"], repo), {})
    items = scores.get("items") if isinstance(scores, dict) else []
    path = repo_path(cfg.get("labels_path") or "data/driving_value/labels.json", repo)
    existing = load_json(path, {"version": 1, "labels": {}})
    labels = existing.get("labels") if isinstance(existing.get("labels"), dict) else {}
    added = 0
    for sku in ("long_ambient", "shorts_hook", "rain_night"):
        ranked = sorted(
            [x for x in items if (x.get("scores") or {}).get(sku, {}).get("eligible")],
            key=lambda x: float((x.get("scores") or {}).get(sku, {}).get("score") or 0),
            reverse=True,
        )[:15]
        for it in ranked:
            aid = str(it.get("id") or "")
            if not aid or aid in labels:
                continue
            labels[aid] = {
                "path": it.get("path"),
                "sku_hint": sku,
                "keep": None,
                "reject": None,
                "notes": "",
            }
            added += 1
    payload = {
        "version": 1,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "instruction": "Set keep=true or reject=true per id; re-run train/export to apply.",
        "labels": labels,
    }
    write_json(path, payload)
    log(f"labels seeded: +{added} total={len(labels)} → {path}")
    return 0


def cmd_enrich(cfg: dict[str, Any], repo: Path, *, dry_run: bool = False) -> int:
    """Force frame sampling on high-score shortlist, then rewrite features cache."""
    scores = load_json(repo_path(cfg["scores_path"], repo), {})
    items = scores.get("items") if isinstance(scores, dict) else []
    if not items:
        log("ERROR: no scores; run score first")
        return 2
    en = cfg.get("enrich") or {}
    top_n = int(en.get("top_n_per_sku") or 20)
    max_total = int(en.get("max_total") or 48)
    max_gb = float(en.get("max_gb") or 22)
    feat_by_path = {r["path"]: r for r in load_features(cfg, repo)}
    picks: list[str] = []
    seen: set[str] = set()
    for sku in ("long_ambient", "shorts_hook", "rain_night"):
        ranked = sorted(
            [x for x in items if (x.get("scores") or {}).get(sku, {}).get("eligible")],
            key=lambda x: float((x.get("scores") or {}).get(sku, {}).get("score") or 0),
            reverse=True,
        )
        n = 0
        for it in ranked:
            p = str(it.get("path") or "")
            if not p or p in seen:
                continue
            row = feat_by_path.get(p) or {}
            gb = float(row.get("size_gb") or 0)
            if gb <= 0:
                try:
                    gb = Path(p).stat().st_size / (1024**3)
                except OSError:
                    continue
            if gb > max_gb:
                continue
            fr = row.get("frame") or {}
            if fr and not fr.get("skipped") and "mean_luma" in fr:
                continue  # already enriched
            seen.add(p)
            picks.append(p)
            n += 1
            if n >= top_n or len(picks) >= max_total:
                break
        if len(picks) >= max_total:
            break
    log(f"enrich shortlist: {len(picks)} (max_gb={max_gb})")
    if dry_run:
        for p in picks[:20]:
            log(f"  DRY enrich {Path(p).name}")
        return 0

    # Temporarily allow frames even if config has enabled=false
    fs = dict(cfg.get("frame_sample") or {})
    fs["enabled"] = True
    fs["skip_if_gb_over"] = max(max_gb, float(fs.get("skip_if_gb_over") or 25))
    cfg_frames = dict(cfg)
    cfg_frames["frame_sample"] = fs

    cache_path = repo_path(cfg["catalog_cache_path"], repo)
    cache = load_json(cache_path, {"version": 1, "items": {}})
    cache_items: dict[str, Any] = cache.get("items") if isinstance(cache.get("items"), dict) else {}
    timeout = int(cfg.get("ffprobe_timeout_sec") or 90)
    updated = 0
    for i, path in enumerate(picks, 1):
        p = Path(path)
        log(f"[{i}/{len(picks)}] enrich {p.name}")
        try:
            st = p.stat()
        except OSError as e:
            log(f"  skip: {e}")
            continue
        disc = {
            "path": str(p.resolve()),
            "pool": (feat_by_path.get(path) or {}).get("pool") or "unknown",
            "size_bytes": int(st.st_size),
            "mtime": float(st.st_mtime),
            "primary_skus": (feat_by_path.get(path) or {}).get("primary_skus") or [],
        }
        meta = ffprobe_meta(p, timeout)
        frame = sample_frame_stats(p, float(meta.get("duration_sec") or 0), cfg_frames)
        row = build_feature_row(disc, meta, frame, cfg)
        sig = f"{disc['size_bytes']}:{int(disc['mtime'])}"
        cache_items[str(p.resolve())] = {"sig": sig, "feature": row}
        # also key by original path string if different
        cache_items[path] = {"sig": sig, "feature": row}
        feat_by_path[path] = row
        feat_by_path[str(p.resolve())] = row
        updated += 1
        if i % 5 == 0:
            write_json(cache_path, {"version": 1, "updated_at": datetime.now(timezone.utc).isoformat(), "items": cache_items})

    write_json(cache_path, {"version": 1, "updated_at": datetime.now(timezone.utc).isoformat(), "items": cache_items})
    # rewrite features from cache (prefer enriched)
    all_rows = []
    for key, entry in cache_items.items():
        feat = entry.get("feature") if isinstance(entry, dict) else None
        if isinstance(feat, dict) and feat.get("path"):
            all_rows.append(feat)
    # dedupe by path
    dedup: dict[str, dict[str, Any]] = {}
    for r in all_rows:
        dedup[str(r["path"])] = r
    features_path = repo_path(cfg["features_path"], repo)
    ensure_parent(features_path)
    with features_path.open("w", encoding="utf-8") as fh:
        for r in sorted(dedup.values(), key=lambda x: x["path"]):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    log(f"enrich done: updated={updated} features={len(dedup)}")
    return 0


def cmd_all(cfg: dict[str, Any], repo: Path, *, limit: int | None, no_frames: bool, dry_run: bool) -> int:
    rc = cmd_catalog(cfg, repo, limit=limit, no_frames=no_frames, dry_run=dry_run)
    if rc or dry_run:
        return rc
    rc = cmd_score(cfg, repo)
    if rc:
        return rc
    rc = cmd_train(cfg, repo)
    if rc:
        return rc
    model = load_json(repo_path(cfg["model_path"], repo), {})
    rc = cmd_score(cfg, repo, model=model)
    if rc:
        return rc
    rc = cmd_eval(cfg, repo)
    if rc:
        return rc
    cmd_seed_labels(cfg, repo)
    if cfg.get("export_queues", True):
        return cmd_export(cfg, repo)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Driving Value Engine v1 (train/score/export; no YouTube upload)")
    ap.add_argument(
        "command",
        nargs="?",
        default="all",
        choices=["catalog", "score", "train", "eval", "enrich", "export", "seed-labels", "all"],
    )
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    ap.add_argument("--limit", type=int, default=None, help="Only process first N discovered files")
    ap.add_argument("--no-frames", action="store_true", help="Skip ffmpeg frame sampling")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    cfg = load_cfg(args.config)
    log(f"phase={cfg.get('phase')} youtube_integration={cfg.get('youtube_integration')} (engine never uploads)")
    if args.command == "catalog":
        return cmd_catalog(cfg, _REPO, limit=args.limit, no_frames=args.no_frames, dry_run=args.dry_run)
    if args.command == "score":
        model = load_json(repo_path(cfg["model_path"], _REPO), {})
        return cmd_score(cfg, _REPO, model=model if model else None)
    if args.command == "train":
        return cmd_train(cfg, _REPO)
    if args.command == "eval":
        return cmd_eval(cfg, _REPO)
    if args.command == "enrich":
        return cmd_enrich(cfg, _REPO, dry_run=args.dry_run)
    if args.command == "export":
        return cmd_export(cfg, _REPO)
    if args.command == "seed-labels":
        return cmd_seed_labels(cfg, _REPO)
    return cmd_all(cfg, _REPO, limit=args.limit, no_frames=args.no_frames, dry_run=args.dry_run)


if __name__ == "__main__":
    sys.exit(main())
