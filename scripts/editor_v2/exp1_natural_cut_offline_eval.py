#!/usr/bin/env python3
"""
Experiment 1 — Natural Cut Offline Evaluation

OFFLINE ONLY. Does not modify production natural_cut_finder or Editor V2 weights.
Same EDIT BLOCK KEEP/REMOVE structure; only exact boundary timestamps vary.
"""

from __future__ import annotations

import html
import json
import math
import shutil
import statistics
import subprocess
import time
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / "artifacts" / "editor_v2"
OUT = ROOT / "data" / "editor_v2" / "research" / "experiments" / "natural_cut_exp1"
WINDOW_SEC = 5.0  # refine only within ±5s (matches production max ±6s spirit)
STEP_SEC = 0.5
MIN_BLOCK_SIDE = 3.0
METHODS = ("CURRENT", "MOTION", "VISUAL_CHANGE", "SEMANTIC_EVENT", "ROUTE_EVENT", "HYBRID")

SAMPLES = [
    {
        "label": "A_Jerome",
        "asset_id": "9d9ea18402be53b1",
        "source": Path(
            "/Volumes/SV_BACKUP/DJI_素材库/SD_Card/DCIM/DJI_001_A01/DJI_20260803211527_0031_D.MP4"
        ),
    },
    {
        "label": "B_EditBlockValidation",
        "asset_id": "ade75dd072e3d137",
        "source": Path(
            "/Volumes/SV_CACHE/DJI_素材库/SD_Card/DCIM/DJI_001_A01/DJI_20260725160312_0002_D.MP4"
        ),
    },
]


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text())


def _seg_at(segments: list[dict], t: float) -> dict | None:
    for s in segments:
        if float(s["start_time"]) <= t < float(s["end_time"]) - 1e-6:
            return s
    if segments and t >= float(segments[-1]["start_time"]):
        return segments[-1]
    return None


def _interp_field(segments: list[dict], t: float, key: str, default: float = 0.0) -> float:
    s = _seg_at(segments, t)
    if not s:
        return default
    return float(s.get(key) if s.get(key) is not None else default)


def _action_boundaries(blocks: list[dict]) -> list[dict]:
    out = []
    for i in range(1, len(blocks)):
        a, b = blocks[i - 1], blocks[i]
        if a.get("recommended_action") == b.get("recommended_action"):
            continue
        out.append(
            {
                "index": i,
                "boundary": float(b["start"]),
                "left_block": a.get("block_id"),
                "right_block": b.get("block_id"),
                "left_action": a.get("recommended_action"),
                "right_action": b.get("recommended_action"),
                "left_start": float(a["start"]),
                "left_end": float(a["end"]),
                "right_start": float(b["start"]),
                "right_end": float(b["end"]),
            }
        )
    return out


def _candidate_times(bound: dict) -> list[float]:
    t0 = bound["boundary"]
    lo = max(bound["left_start"] + MIN_BLOCK_SIDE, t0 - WINDOW_SEC)
    hi = min(bound["right_end"] - MIN_BLOCK_SIDE, t0 + WINDOW_SEC)
    if hi <= lo:
        return [round(t0, 3)]
    times = []
    t = lo
    while t <= hi + 1e-9:
        times.append(round(t, 3))
        t += STEP_SEC
    if not any(abs(x - t0) < 1e-6 for x in times):
        times.append(round(t0, 3))
        times.sort()
    return times


def _extract_frame(source: Path, t: float, dest: Path) -> Path | None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size > 1000:
        return dest
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{t:.3f}",
        "-i",
        str(source),
        "-frames:v",
        "1",
        "-q:v",
        "3",
        "-y",
        str(dest),
    ]
    try:
        subprocess.run(cmd, check=True, timeout=60)
    except Exception:
        return None
    return dest if dest.is_file() and dest.stat().st_size > 500 else None


def _gray_hist_entropy(img_bgr: np.ndarray) -> tuple[np.ndarray, float]:
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    hist = cv2.calcHist([gray], [0], None, [32], [0, 256]).flatten()
    hist = hist / (hist.sum() + 1e-9)
    ent = float(-np.sum(hist * np.log2(hist + 1e-12)))
    return hist, ent


def _optical_flow_mag(prev: np.ndarray, cur: np.ndarray) -> float:
    g0 = cv2.cvtColor(prev, cv2.COLOR_BGR2GRAY)
    g1 = cv2.cvtColor(cur, cv2.COLOR_BGR2GRAY)
    g0 = cv2.resize(g0, (320, 180))
    g1 = cv2.resize(g1, (320, 180))
    flow = cv2.calcOpticalFlowFarneback(g0, g1, None, 0.5, 3, 15, 3, 5, 1.2, 0)
    mag = np.sqrt(flow[..., 0] ** 2 + flow[..., 1] ** 2)
    return float(np.median(mag))


@dataclass
class FrameCache:
    source: Path
    work: Path
    images: dict[float, np.ndarray] = field(default_factory=dict)
    hist: dict[float, np.ndarray] = field(default_factory=dict)
    entropy: dict[float, float] = field(default_factory=dict)

    def get(self, t: float) -> np.ndarray | None:
        t = round(t, 3)
        if t in self.images:
            return self.images[t]
        path = self.work / f"f_{int(t * 1000):08d}.jpg"
        got = _extract_frame(self.source, t, path)
        if not got:
            return None
        img = cv2.imread(str(got))
        if img is None:
            return None
        # downscale for speed
        img = cv2.resize(img, (640, 360))
        self.images[t] = img
        h, e = _gray_hist_entropy(img)
        self.hist[t] = h
        self.entropy[t] = e
        return img


def _route_event_score(t: float, events: list[dict]) -> tuple[float, str | None]:
    best = 0.0
    best_e = None
    for e in events:
        et = str(e.get("event_type") or "")
        if et in ("START", "END"):
            continue
        ts = float(e.get("timestamp") or 0)
        d = abs(ts - t)
        if d > WINDOW_SEC:
            continue
        # completion alignment: ENTER/EXIT preferred at exact time
        base = max(0.0, 1.0 - d / WINDOW_SEC)
        if et.endswith("_EXIT") or et.endswith("_ENTER") or "CHANGE" in et:
            base *= 1.15
        conf = float(e.get("confidence") or 0.5)
        score = base * (0.5 + 0.5 * conf) * 100.0
        if score > best:
            best = score
            best_e = et
    return round(best, 2), best_e


def _semantic_change(segments: list[dict], t: float) -> tuple[float, dict]:
    before = _seg_at(segments, max(0.0, t - 2.5))
    after = _seg_at(segments, t + 0.1)
    if not before or not after:
        return 0.0, {}
    score = 0.0
    detail: dict[str, Any] = {}
    if (before.get("scene_type") or "") != (after.get("scene_type") or ""):
        score += 40
        detail["scene_type"] = f"{before.get('scene_type')}→{after.get('scene_type')}"
    if (before.get("road_name") or "") != (after.get("road_name") or "") and (
        before.get("road_name") or after.get("road_name")
    ):
        score += 35
        detail["road"] = f"{before.get('road_name')}→{after.get('road_name')}"
    if bool(before.get("bridge")) != bool(after.get("bridge")):
        score += 45
        detail["bridge"] = True
    if bool(before.get("tunnel")) != bool(after.get("tunnel")):
        score += 45
        detail["tunnel"] = True
    # interest delta (environment / traffic state proxy)
    ib = float(before.get("interest_score") or 0)
    ia = float(after.get("interest_score") or 0)
    score += min(25.0, abs(ia - ib) * 0.8)
    detail["interest_delta"] = round(ia - ib, 2)
    return round(min(100.0, score), 2), detail


def _motion_profile(segments: list[dict], t: float) -> dict[str, float]:
    # sample DNA motion around t
    samples = []
    for dt in (-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0):
        samples.append(_interp_field(segments, max(0.0, t + dt), "motion_score", 50.0))
    m0 = samples[3]
    m_before = statistics.mean(samples[:3])
    m_after = statistics.mean(samples[4:])
    peak = max(samples)
    # mid-action if near local peak while high
    mid_turn = 1.0 if (m0 >= peak - 5 and m0 >= 62) else 0.0
    # completion: peak was before cut and motion declining
    completion = max(0.0, (m_before - m_after) / 40.0)
    if m_before > m0 and m0 <= m_after + 2:
        # still rising into after — mid action
        mid_turn = max(mid_turn, 0.7)
        completion *= 0.3
    stationary = _interp_field(segments, t, "stationary_probability", 0.0)
    shake = _interp_field(segments, t, "shake", 0.0)
    blur = _interp_field(segments, t, "blur", 0.0)
    stability = max(0.0, min(100.0, stationary * 0.55 + (100 - m0) * 0.35 + (100 - shake) * 0.1))
    return {
        "motion_score": round(m0, 2),
        "motion_before": round(m_before, 2),
        "motion_after": round(m_after, 2),
        "motion_stability": round(stability, 2),
        "completion": round(min(1.0, completion), 3),
        "mid_turn": mid_turn,
        "shake": round(shake, 2),
        "blur": round(blur, 2),
        "stationary": round(stationary, 2),
    }


def _penalties(
    *,
    motion: dict[str, float],
    flow_mag: float | None,
    visual_change: float | None,
    route_break: bool,
    continuity_break: bool,
) -> tuple[list[str], float]:
    flags: list[str] = []
    pen = 0.0
    if motion["mid_turn"] >= 0.7:
        flags.append("mid_turn")
        pen += 35.0
    if motion["motion_score"] >= 72 and motion["completion"] < 0.25:
        flags.append("rapid_camera_motion")
        pen += 20.0
    if motion["blur"] >= 55:
        flags.append("blur")
        pen += 18.0
    if motion["shake"] >= 60:
        flags.append("extreme_vibration")
        pen += 18.0
    if flow_mag is not None and flow_mag >= 6.5 and motion["completion"] < 0.3:
        flags.append("rapid_camera_motion")
        pen += 12.0
    # high visual change during mid-turn is especially bad
    if visual_change is not None and visual_change >= 45 and motion["mid_turn"] >= 0.7:
        flags.append("mid_intersection")  # proxy: chaotic mid-action visual jump
        pen += 25.0
    if motion["stationary"] >= 70 and motion["motion_score"] <= 35:
        # cutting during long wait can feel like traffic-light interruption if not bookend
        # mild: only if we also have low interest — handled softly
        pass
    if route_break:
        flags.append("route_transition_break")
        pen += 30.0
    if continuity_break:
        flags.append("continuity_break")
        pen += 25.0
    return flags, pen


def _current_pick(
    boundary: float,
    events: list[dict],
    segments: list[dict],
    candidates: list[float],
) -> float:
    """Mirror production natural_cut_finder preference without mutating production."""
    t = boundary
    reason_snap = False
    for e in events:
        et = float(e.get("timestamp") or 0)
        if abs(et - boundary) <= 8:
            t = et
            reason_snap = True
            break
    if not reason_snap:
        for s in segments:
            st = float(s.get("start_time") or 0)
            if abs(st - boundary) <= 6 and float(s.get("stationary_probability") or 0) >= 55:
                t = st
                break
    # clamp to candidate window
    best = min(candidates, key=lambda c: abs(c - t))
    return best


def score_candidate(
    *,
    method: str,
    t: float,
    boundary: float,
    segments: list[dict],
    events: list[dict],
    continuity_windows: list[dict],
    frame_cache: FrameCache | None,
    prev_t: float | None,
) -> dict[str, Any]:
    motion = _motion_profile(segments, t)
    sem_score, sem_detail = _semantic_change(segments, t)
    route_score, route_et = _route_event_score(t, events)

    visual_change = None
    entropy_change = None
    flow_mag = None
    if frame_cache is not None:
        img = frame_cache.get(t)
        img_b = frame_cache.get(max(0.0, t - 0.5))
        if img is not None and img_b is not None and t in frame_cache.hist and (t - 0.5) in frame_cache.hist:
            h0 = frame_cache.hist[round(t - 0.5, 3)] if round(t - 0.5, 3) in frame_cache.hist else frame_cache.hist.get(t)
            # ensure both loaded
            frame_cache.get(round(t - 0.5, 3))
            tb = round(t - 0.5, 3)
            if tb in frame_cache.hist and t in frame_cache.hist:
                visual_change = float(
                    cv2.compareHist(frame_cache.hist[tb], frame_cache.hist[t], cv2.HISTCMP_BHATTACHARYYA) * 100.0
                )
                entropy_change = abs(frame_cache.entropy[t] - frame_cache.entropy[tb])
                try:
                    flow_mag = _optical_flow_mag(frame_cache.images[tb], frame_cache.images[t])
                except Exception:
                    flow_mag = None

    # continuity: don't cut inside protected window core (away from edges)
    continuity_break = False
    for w in continuity_windows:
        a, b = float(w.get("start") or w.get("approach_start") or 0), float(w.get("end") or w.get("depart_end") or 0)
        if a + 2 < t < b - 2:
            continuity_break = True
            break

    # route break: cut mid-transition (just after ENTER / mid short crossing), not at EXIT completion
    route_break = False
    typed = [(str(e.get("event_type") or ""), float(e.get("timestamp") or 0)) for e in events]
    for et, ts in typed:
        if et.endswith("_ENTER") and 0.5 < (t - ts) < 8.0:
            route_break = True  # interrupted entry
        if et.endswith("_EXIT") and 0.5 < (ts - t) < 4.0:
            # cutting just before exit can truncate completion — mild
            pass
    enters = [ts for et, ts in typed if et.endswith("_ENTER")]
    exits = [ts for et, ts in typed if et.endswith("_EXIT")]
    for en in enters:
        later = [ex for ex in exits if ex > en]
        if not later:
            continue
        ex = min(later)
        span = ex - en
        if span <= 90 and (en + 6) < t < (ex - 6):
            route_break = True  # mid short crossing (bridge/tunnel-like)

    flags, pen = _penalties(
        motion=motion,
        flow_mag=flow_mag,
        visual_change=visual_change,
        route_break=route_break,
        continuity_break=continuity_break,
    )

    # method scores (higher better) before penalties
    completion = motion["completion"]
    stability = motion["motion_stability"]
    vc = visual_change if visual_change is not None else 0.0

    if method == "MOTION":
        raw = 0.55 * stability + 40.0 * completion + 0.2 * (100 - motion["motion_score"])
    elif method == "VISUAL_CHANGE":
        # NOT raw visual peak — prefer completed transition
        raw = 0.45 * vc * (0.25 + 0.75 * max(completion, 0.15)) + 0.25 * stability + 15.0 * completion
    elif method == "SEMANTIC_EVENT":
        raw = 0.7 * sem_score + 25.0 * completion + 0.15 * stability
    elif method == "ROUTE_EVENT":
        raw = 0.85 * route_score + 20.0 * completion + 0.1 * stability
    elif method == "HYBRID":
        raw = (
            0.22 * stability
            + 28.0 * completion
            + 0.18 * vc * (0.2 + 0.8 * max(completion, 0.1))
            + 0.25 * sem_score
            + 0.28 * route_score
        )
    else:  # CURRENT scored for reporting only
        raw = 50.0 - abs(t - boundary) * 2.0

    final = raw - pen
    # slight preference to stay near boundary if ties
    final -= abs(t - boundary) * 0.35

    before_seg = _seg_at(segments, max(0.0, t - 1.0))
    after_seg = _seg_at(segments, t + 0.5)
    return {
        "timestamp": t,
        "motion_score": motion["motion_score"],
        "motion_stability": motion["motion_stability"],
        "motion_completion": completion,
        "visual_change_score": None if visual_change is None else round(visual_change, 2),
        "entropy_change": None if entropy_change is None else round(entropy_change, 3),
        "flow_mag": None if flow_mag is None else round(flow_mag, 3),
        "semantic_change_score": sem_score,
        "event_boundary_score": sem_score,
        "route_event_score": route_score,
        "route_event_type": route_et,
        "before_context": {
            "scene_type": (before_seg or {}).get("scene_type"),
            "motion": (before_seg or {}).get("motion_score"),
            "stationary": (before_seg or {}).get("stationary_probability"),
            "road": (before_seg or {}).get("road_name"),
        },
        "after_context": {
            "scene_type": (after_seg or {}).get("scene_type"),
            "motion": (after_seg or {}).get("motion_score"),
            "stationary": (after_seg or {}).get("stationary_probability"),
            "road": (after_seg or {}).get("road_name"),
            "semantic": sem_detail,
        },
        "distance_from_original_boundary": round(t - boundary, 3),
        "raw_score": round(raw, 2),
        "penalty": round(pen, 2),
        "final_candidate_score": round(final, 2),
        "risk_flags": flags,
        "method": method,
    }


def apply_boundary_adjustments(blocks: list[dict], adjustments: dict[int, float]) -> list[dict]:
    out = deepcopy(blocks)
    for i, t in adjustments.items():
        if i < 1 or i >= len(out):
            continue
        left, right = out[i - 1], out[i]
        if t < float(left["start"]) + MIN_BLOCK_SIDE or t > float(right["end"]) - MIN_BLOCK_SIDE:
            continue
        # preserve actions; only move shared boundary
        left["end"] = round(t, 3)
        left["duration"] = round(float(left["end"]) - float(left["start"]), 3)
        right["start"] = round(t, 3)
        right["duration"] = round(float(right["end"]) - float(right["start"]), 3)
        right["natural_cut_exp"] = True
    return out


def build_simple_edl(asset_id: str, source: str, blocks: list[dict]) -> dict:
    timeline = []
    for b in blocks:
        if b.get("recommended_action") == "REMOVE":
            continue
        timeline.append(
            {
                "phase": b.get("story_role") or "TRAVEL",
                "segment_id": b.get("block_id"),
                "block_id": b.get("block_id"),
                "start_time": b["start"],
                "end_time": b["end"],
                "decision": "KEEP",
            }
        )
    return {
        "schema": "editor_v2_edl",
        "asset_id": asset_id,
        "source": source,
        "edit_mode": "EDIT_BLOCKS",
        "timeline": timeline,
        "edit_blocks": blocks,
        "segments": {"KEEP": timeline, "REMOVE": [], "SHORTEN": [], "PROTECTED": []},
        "cold_open": None,
        "audio_plan": {"mode": "music"},
        "stats": {"clip_count": len(timeline)},
    }


def render_edl_preview(source: Path, edl: dict, dest: Path, max_preview_sec: float = 90.0) -> dict:
    """Local ffmpeg concat render into experiment folder (does not touch production preview.mp4)."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    clips: list[tuple[float, float]] = []
    total = 0.0
    for row in edl.get("timeline") or []:
        a, b = float(row["start_time"]), float(row["end_time"])
        if b <= a:
            continue
        take = min(b - a, max_preview_sec - total)
        if take < 1.0:
            continue
        clips.append((a, a + take))
        total += take
        if total >= max_preview_sec:
            break
    if not clips:
        return {"ok": False, "error": "NO_CLIPS", "path": None}

    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    work = dest.parent / f"_parts_{dest.stem}"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    parts = []
    try:
        for i, (a, b) in enumerate(clips):
            part = work / f"p{i:03d}.mp4"
            subprocess.run(
                [
                    ffmpeg,
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-ss",
                    f"{a:.3f}",
                    "-i",
                    str(source),
                    "-t",
                    f"{(b - a):.3f}",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "23",
                    "-an",
                    "-y",
                    str(part),
                ],
                check=True,
                timeout=300,
            )
            parts.append(part)
        lst = work / "concat.txt"
        lst.write_text("".join(f"file '{p}'\n" for p in parts))
        subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(lst),
                "-c",
                "copy",
                "-y",
                str(dest),
            ],
            check=True,
            timeout=120,
        )
    except Exception as e:
        return {"ok": False, "error": str(e), "path": None}
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {"ok": dest.is_file(), "path": str(dest), "clips": len(clips), "duration": round(total, 2)}


def evaluate_method_cuts(boundaries: list[dict], picks: dict[int, dict]) -> dict:
    deltas = [abs(picks[b["index"]]["timestamp"] - b["boundary"]) for b in boundaries if b["index"] in picks]
    flags_all = []
    for b in boundaries:
        flags_all.extend(picks.get(b["index"], {}).get("risk_flags") or [])
    from collections import Counter

    c = Counter(flags_all)
    adjusted = sum(1 for d in deltas if d >= 0.25)
    return {
        "total_boundaries": len(boundaries),
        "boundaries_adjusted": adjusted,
        "median_adjustment_sec": round(statistics.median(deltas), 3) if deltas else 0.0,
        "mean_adjustment_sec": round(statistics.mean(deltas), 3) if deltas else 0.0,
        "motion_interrupted_cuts": c.get("rapid_camera_motion", 0),
        "mid_turn_cuts": c.get("mid_turn", 0),
        "mid_intersection_cuts": c.get("mid_intersection", 0),
        "event_aligned_cuts": sum(
            1 for b in boundaries if (picks.get(b["index"], {}).get("route_event_score") or 0) >= 40
        ),
        "stable_phase_cuts": sum(
            1 for b in boundaries if (picks.get(b["index"], {}).get("motion_stability") or 0) >= 55
        ),
        "route_event_aligned_cuts": sum(
            1 for b in boundaries if (picks.get(b["index"], {}).get("route_event_type"))
        ),
        "bad_cut_risk": sum(c.values()),
        "continuity_risk": c.get("continuity_break", 0) + c.get("route_transition_break", 0),
        "flag_counts": dict(c),
        "mean_final_score": round(
            statistics.mean([picks[b["index"]]["final_candidate_score"] for b in boundaries if b["index"] in picks]),
            2,
        )
        if boundaries
        else 0.0,
    }


def run_sample(sample: dict, *, extract_frames: bool = True) -> dict:
    aid = sample["asset_id"]
    label = sample["label"]
    art = ART / aid
    source = Path(sample["source"])
    if not source.is_file():
        # fall back to dna source
        dna0 = _load_json(art / "scene_dna.json")
        source = Path(dna0["source"])
    if not source.is_file():
        return {"ok": False, "label": label, "error": f"source_missing:{source}"}

    t0 = time.time()
    blocks = _load_json(art / "EDIT_BLOCKS.json")["blocks"]
    # strip bloated segment id lists for speed in copies
    for b in blocks:
        b.pop("segments", None)
    dna = _load_json(art / "scene_dna.json")
    segments = dna["segments"]
    events = _load_json(art / "ROUTE_EVENTS.json").get("events") or []
    cont_path = art / "CONTINUITY_WINDOWS.json"
    continuity = []
    if cont_path.is_file():
        cw = _load_json(cont_path)
        continuity = cw.get("windows") or cw.get("continuity_windows") or []

    # verify KEEP/REMOVE fingerprint unchanged by experiment
    action_fingerprint = [(b["block_id"], b["recommended_action"], round(float(b["start"]), 3), round(float(b["end"]), 3)) for b in blocks]

    boundaries = _action_boundaries(blocks)
    sample_out = OUT / label
    sample_out.mkdir(parents=True, exist_ok=True)
    frame_dir = art / "natural_cut_exp1" / "frames"
    frame_cache = FrameCache(source=source, work=frame_dir) if extract_frames else None

    # Pre-extract frames for all candidate times (batched)
    all_times: set[float] = set()
    cand_map: dict[int, list[float]] = {}
    for b in boundaries:
        cands = _candidate_times(b)
        cand_map[b["index"]] = cands
        for t in cands:
            all_times.add(t)
            all_times.add(round(max(0.0, t - 0.5), 3))

    errors: list[str] = []
    if frame_cache:
        for t in sorted(all_times):
            if frame_cache.get(t) is None:
                errors.append(f"frame_fail@{t}")

    method_picks: dict[str, dict[int, dict]] = {m: {} for m in METHODS}
    all_candidates: list[dict] = []

    for b in boundaries:
        cands = cand_map[b["index"]]
        scored_by_method: dict[str, list[dict]] = {m: [] for m in METHODS if m != "CURRENT"}

        # CURRENT
        cur_t = _current_pick(b["boundary"], events, segments, cands)
        cur_feat = score_candidate(
            method="CURRENT",
            t=cur_t,
            boundary=b["boundary"],
            segments=segments,
            events=events,
            continuity_windows=continuity,
            frame_cache=frame_cache,
            prev_t=None,
        )
        cur_feat["reason_selected"] = "production_natural_cut_finder_mirror"
        method_picks["CURRENT"][b["index"]] = cur_feat

        for t in cands:
            for m in METHODS:
                if m == "CURRENT":
                    continue
                feat = score_candidate(
                    method=m,
                    t=t,
                    boundary=b["boundary"],
                    segments=segments,
                    events=events,
                    continuity_windows=continuity,
                    frame_cache=frame_cache,
                    prev_t=None,
                )
                scored_by_method[m].append(feat)
                all_candidates.append({**feat, "boundary_index": b["index"], "original_boundary": b["boundary"]})

        for m, lst in scored_by_method.items():
            best = max(lst, key=lambda x: x["final_candidate_score"])
            best = dict(best)
            best["reason_selected"] = (
                f"{m}: score={best['final_candidate_score']} "
                f"completion={best['motion_completion']} "
                f"stability={best['motion_stability']} "
                f"route={best['route_event_type'] or '-'} "
                f"flags={','.join(best['risk_flags']) or 'none'}"
            )
            method_picks[m][b["index"]] = best

    metrics = {m: evaluate_method_cuts(boundaries, method_picks[m]) for m in METHODS}

    # pick experimental winner by composite: fewer mid_turn + lower bad_cut + higher stable + higher event align
    def rank_key(m: str) -> tuple:
        met = metrics[m]
        return (
            -met["mid_turn_cuts"],
            -met["bad_cut_risk"],
            met["stable_phase_cuts"],
            met["event_aligned_cuts"],
            met["mean_final_score"],
        )

    experimental_methods = [m for m in METHODS if m != "CURRENT"]
    winner = max(experimental_methods, key=rank_key)

    # Apply adjustments for CURRENT and winner; verify actions unchanged
    def adj_map(picks: dict[int, dict]) -> dict[int, float]:
        return {i: float(p["timestamp"]) for i, p in picks.items()}

    blocks_current = apply_boundary_adjustments(blocks, adj_map(method_picks["CURRENT"]))
    blocks_best = apply_boundary_adjustments(blocks, adj_map(method_picks[winner]))

    def action_seq(bs: list[dict]) -> list[str]:
        return [str(b.get("recommended_action")) for b in bs]

    assert action_seq(blocks) == action_seq(blocks_current) == action_seq(blocks_best)
    assert len(blocks) == len(blocks_current) == len(blocks_best)

    edl_cur = build_simple_edl(aid, str(source), blocks_current)
    edl_best = build_simple_edl(aid, str(source), blocks_best)
    prev_dir = art / "natural_cut_exp1"
    prev_dir.mkdir(parents=True, exist_ok=True)
    (sample_out / "EDIT_BLOCKS_CURRENT_CUTS.json").write_text(
        json.dumps({"schema": "EXP1_BLOCKS", "blocks": blocks_current}, indent=2) + "\n"
    )
    (sample_out / "EDIT_BLOCKS_BEST_CUTS.json").write_text(
        json.dumps({"schema": "EXP1_BLOCKS", "winner": winner, "blocks": blocks_best}, indent=2) + "\n"
    )
    (sample_out / "CANDIDATE_CUT_MAP.json").write_text(
        json.dumps(
            {
                "schema": "NATURAL_CUT_CANDIDATE_MAP_v1",
                "asset_id": aid,
                "window_sec": WINDOW_SEC,
                "step_sec": STEP_SEC,
                "boundaries": boundaries,
                "method_picks": {
                    m: {str(k): v for k, v in method_picks[m].items()} for m in METHODS
                },
                "candidate_count": len(all_candidates),
            },
            indent=2,
        )
        + "\n"
    )

    preview_cur = render_edl_preview(source, edl_cur, prev_dir / "CURRENT_CUT_PREVIEW.mp4", max_preview_sec=90.0)
    preview_best = render_edl_preview(
        source, edl_best, prev_dir / f"BEST_EXPERIMENTAL_CUT_PREVIEW_{winner}.mp4", max_preview_sec=90.0
    )
    # also stable name
    if preview_best.get("ok") and preview_best.get("path"):
        stable = prev_dir / "BEST_EXPERIMENTAL_CUT_PREVIEW.mp4"
        shutil.copy2(preview_best["path"], stable)
        preview_best["stable_path"] = str(stable)

    # HTML review map
    html_path = sample_out / "NATURAL_CUT_EVAL.html"
    _write_html(
        html_path,
        label=label,
        asset_id=aid,
        boundaries=boundaries,
        method_picks=method_picks,
        metrics=metrics,
        winner=winner,
        frame_dir=frame_dir,
        preview_cur=preview_cur,
        preview_best=preview_best,
    )

    elapsed = round(time.time() - t0, 2)
    return {
        "ok": True,
        "label": label,
        "asset_id": aid,
        "source": str(source),
        "block_count": len(blocks),
        "action_fingerprint_head": action_fingerprint[:3],
        "boundaries": len(boundaries),
        "metrics": metrics,
        "winner": winner,
        "preview_current": preview_cur,
        "preview_best": preview_best,
        "html": str(html_path),
        "candidate_map": str(sample_out / "CANDIDATE_CUT_MAP.json"),
        "elapsed_sec": elapsed,
        "errors": errors[:20],
        "frame_extract_failures": len(errors),
    }


def _write_html(
    path: Path,
    *,
    label: str,
    asset_id: str,
    boundaries: list[dict],
    method_picks: dict,
    metrics: dict,
    winner: str,
    frame_dir: Path,
    preview_cur: dict,
    preview_best: dict,
) -> None:
    rows = []
    for b in boundaries:
        idx = b["index"]
        cur = method_picks["CURRENT"][idx]
        best = method_picks[winner][idx]
        for name, pick in (("CURRENT", cur), (winner, best)):
            t = pick["timestamp"]
            before_img = frame_dir / f"f_{int(max(0, t - 0.5) * 1000):08d}.jpg"
            after_img = frame_dir / f"f_{int(t * 1000):08d}.jpg"
            # use file:// relative if under artifacts — embed as relative path from html is hard;
            # copy thumbs next to html
            thumb_dir = path.parent / "thumbs"
            thumb_dir.mkdir(exist_ok=True)
            b_rel = a_rel = ""
            if before_img.is_file():
                dest = thumb_dir / f"{idx}_{name}_before.jpg"
                if not dest.exists():
                    shutil.copy2(before_img, dest)
                b_rel = f"thumbs/{dest.name}"
            if after_img.is_file():
                dest = thumb_dir / f"{idx}_{name}_after.jpg"
                if not dest.exists():
                    shutil.copy2(after_img, dest)
                a_rel = f"thumbs/{dest.name}"
            rows.append(
                f"""
<tr class="{'win' if name==winner else 'cur'}">
  <td>{idx}</td>
  <td>{html.escape(name)}</td>
  <td>{b['boundary']:.2f}</td>
  <td>{t:.2f}</td>
  <td>{pick['distance_from_original_boundary']:+.2f}</td>
  <td>{pick['final_candidate_score']}</td>
  <td>{pick['motion_score']}</td>
  <td>{pick['motion_stability']}</td>
  <td>{pick.get('visual_change_score')}</td>
  <td>{pick['semantic_change_score']}</td>
  <td>{pick['route_event_score']} ({html.escape(str(pick.get('route_event_type') or '-'))})</td>
  <td>{html.escape(','.join(pick.get('risk_flags') or []) or 'none')}</td>
  <td>{html.escape(str(pick.get('reason_selected') or '')[:160])}</td>
  <td>{'<img src="'+b_rel+'" height="72"/>' if b_rel else '-'}</td>
  <td>{'<img src="'+a_rel+'" height="72"/>' if a_rel else '-'}</td>
</tr>"""
            )

    met_rows = "".join(
        f"<tr><td>{m}</td><td>{metrics[m]['mid_turn_cuts']}</td><td>{metrics[m]['bad_cut_risk']}</td>"
        f"<td>{metrics[m]['stable_phase_cuts']}</td><td>{metrics[m]['event_aligned_cuts']}</td>"
        f"<td>{metrics[m]['median_adjustment_sec']}</td><td>{metrics[m]['mean_final_score']}</td></tr>"
        for m in METHODS
    )
    body = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/><title>NATURAL_CUT_EVAL {label}</title>
<style>
body{{font-family:ui-sans-serif,system-ui;margin:24px;background:#0f1115;color:#e8eaed}}
table{{border-collapse:collapse;width:100%;font-size:12px}}
th,td{{border:1px solid #333;padding:6px;vertical-align:top}}
th{{background:#1c2333;position:sticky;top:0}}
tr.win{{background:#13261a}}
tr.cur{{background:#1a1a1a}}
.meta{{margin-bottom:16px;line-height:1.5}}
a{{color:#8ab4f8}}
</style></head><body>
<h1>NATURAL_CUT_EVAL — {html.escape(label)}</h1>
<div class="meta">
asset_id={html.escape(asset_id)}<br/>
winner=<b>{html.escape(winner)}</b><br/>
preview CURRENT: {html.escape(str(preview_cur.get('path')))}<br/>
preview BEST: {html.escape(str(preview_best.get('stable_path') or preview_best.get('path')))}<br/>
EDIT BLOCK decisions unchanged; only exact cut timestamps compared.
</div>
<h2>Method metrics</h2>
<table><tr><th>method</th><th>mid_turn</th><th>bad_cut_risk</th><th>stable_phase</th><th>event_aligned</th><th>median_adj_s</th><th>mean_score</th></tr>
{met_rows}</table>
<h2>Boundaries (CURRENT vs {html.escape(winner)})</h2>
<table>
<tr>
<th>idx</th><th>method</th><th>original</th><th>chosen</th><th>delta</th><th>score</th>
<th>motion</th><th>stability</th><th>visualΔ</th><th>semantic</th><th>route</th><th>risks</th><th>reason</th>
<th>before</th><th>after</th>
</tr>
{''.join(rows)}
</table>
</body></html>"""
    path.write_text(body)


def aggregate_verdict(results: list[dict]) -> dict:
    # compare CURRENT vs each experimental across samples
    agg = {m: {"mid_turn": 0, "bad_cut": 0, "stable": 0, "event": 0, "samples": 0} for m in METHODS}
    for r in results:
        if not r.get("ok"):
            continue
        for m in METHODS:
            met = r["metrics"][m]
            agg[m]["mid_turn"] += met["mid_turn_cuts"]
            agg[m]["bad_cut"] += met["bad_cut_risk"]
            agg[m]["stable"] += met["stable_phase_cuts"]
            agg[m]["event"] += met["event_aligned_cuts"]
            agg[m]["samples"] += 1

    def better(m: str) -> tuple:
        a = agg[m]
        return (-a["mid_turn"], -a["bad_cut"], a["stable"], a["event"])

    experimental = [m for m in METHODS if m != "CURRENT"]
    win = max(experimental, key=better)
    cur = agg["CURRENT"]
    w = agg[win]
    # material improvement?
    mid_improved = w["mid_turn"] < cur["mid_turn"]
    bad_not_worse = w["bad_cut"] <= cur["bad_cut"]
    stable_better = w["stable"] > cur["stable"]
    event_better = w["event"] >= cur["event"]
    if mid_improved and bad_not_worse and (stable_better or event_better):
        material = "YES" if (cur["mid_turn"] - w["mid_turn"]) >= 2 or (w["stable"] - cur["stable"]) >= 3 else "PARTIAL"
        recommend = "ADAPT" if material in ("YES", "PARTIAL") else "KEEP CURRENT"
    elif mid_improved and bad_not_worse:
        material = "PARTIAL"
        recommend = "ADAPT"
    else:
        material = "NO"
        recommend = "KEEP CURRENT"
    if material == "NO":
        recommend = "KEEP CURRENT"

    return {
        "aggregate": agg,
        "WINNER": win,
        "MATERIAL_IMPROVEMENT": material,
        "RECOMMEND": recommend,
        "notes": (
            "Winner by offline proxies (mid_turn↓, bad_cut↓, stable↑, event↑). "
            "Human A/B preview judgment still required before any production change."
        ),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    for sample in SAMPLES:
        print(f"=== RUN {sample['label']} ===", flush=True)
        r = run_sample(sample, extract_frames=True)
        results.append(r)
        print(json.dumps({k: r.get(k) for k in ("ok", "label", "boundaries", "winner", "elapsed_sec", "errors")}, indent=2), flush=True)

    verdict = aggregate_verdict(results)
    report = {
        "schema": "NATURAL_CUT_EXP1_REPORT_v1",
        "window_sec": WINDOW_SEC,
        "step_sec": STEP_SEC,
        "methods": list(METHODS),
        "results": results,
        "verdict": verdict,
    }
    (OUT / "REPORT.json").write_text(json.dumps(report, indent=2) + "\n")

    # markdown summary
    lines = [
        "# NATURAL CUT EXPERIMENT 1 — OFFLINE EVAL",
        "",
        "## 1. Test videos",
    ]
    for r in results:
        lines.append(f"- **{r.get('label')}** `{r.get('asset_id')}` — boundaries={r.get('boundaries')} ok={r.get('ok')}")
        if r.get("source"):
            lines.append(f"  - source: `{r['source']}`")
    lines += [
        "",
        "## 2. Methods tested",
        ", ".join(METHODS),
        "",
        "## 3–6. Metrics (per sample)",
    ]
    for r in results:
        if not r.get("ok"):
            lines.append(f"### {r.get('label')} ERROR: {r.get('error')}")
            continue
        lines.append(f"### {r['label']} (local winner: {r['winner']})")
        lines.append("| method | mid_turn | bad_cut_risk | stable | event_aligned | median_adj_s | mean_score |")
        lines.append("|--------|----------|--------------|--------|---------------|--------------|------------|")
        for m in METHODS:
            met = r["metrics"][m]
            lines.append(
                f"| {m} | {met['mid_turn_cuts']} | {met['bad_cut_risk']} | {met['stable_phase_cuts']} | "
                f"{met['event_aligned_cuts']} | {met['median_adjustment_sec']} | {met['mean_final_score']} |"
            )
        lines.append(f"- HTML: `{r.get('html')}`")
        lines.append(f"- Preview CURRENT: `{r.get('preview_current', {}).get('path')}`")
        lines.append(f"- Preview BEST: `{r.get('preview_best', {}).get('stable_path') or r.get('preview_best', {}).get('path')}`")
        lines.append(f"- Compute: {r.get('elapsed_sec')}s · frame failures: {r.get('frame_extract_failures')}")
        lines.append("")

    v = verdict
    lines += [
        "## FINAL VERDICT",
        "",
        f"- **WINNER:** {v['WINNER']}",
        f"- **MATERIAL_IMPROVEMENT:** {v['MATERIAL_IMPROVEMENT']}",
        f"- **RECOMMEND:** {v['RECOMMEND']}",
        "",
        "Aggregate:",
        "```json",
        json.dumps(v["aggregate"], indent=2),
        "```",
        "",
        "Production `natural_cut_finder.py` was **not** modified.",
        "No commit / push / train.",
        "",
        "STOP — await approval before any ADOPT/ADAPT implementation.",
    ]
    (OUT / "REPORT.md").write_text("\n".join(lines) + "\n")
    print("=== VERDICT ===", flush=True)
    print(json.dumps(v, indent=2), flush=True)
    print("Wrote", OUT / "REPORT.md", flush=True)


if __name__ == "__main__":
    main()
