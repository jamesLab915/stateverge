"""Select clip segments for long-form and shorts outputs."""

from __future__ import annotations

import json
from pathlib import Path

from agents import scene_detect
from agents.audio_analyze import load_silent_intervals
from agents.common import get_config, get_logger, log_error, resolve_path, safe_stem, write_json


def plan_json_path(path: Path, variant: str) -> Path:
    cache = resolve_path("cache_dir") / safe_stem(path)
    cache.mkdir(parents=True, exist_ok=True)
    return cache / f"clip_plan_{variant}.json"


def merge_intervals(intervals: list[dict], duration: float) -> list[tuple[float, float]]:
    """Invert silent intervals → keep segments."""
    if not intervals:
        return [(0.0, duration)]

    silent: list[tuple[float, float]] = []
    for iv in intervals:
        s = float(iv.get("start_sec") or iv.get("start") or 0)
        e = float(iv.get("end_sec") or iv.get("end") or 0)
        if e > s:
            silent.append((s, e))
    silent.sort()

    keep: list[tuple[float, float]] = []
    cursor = 0.0
    for s, e in silent:
        if s > cursor:
            keep.append((cursor, s))
        cursor = max(cursor, e)
    if cursor < duration:
        keep.append((cursor, duration))

    merged: list[tuple[float, float]] = []
    for s, e in keep:
        if e - s < 0.3:
            continue
        if merged and s <= merged[-1][1] + 0.1:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    return merged or [(0.0, duration)]


def select_long_segments(path: Path, duration: float) -> list[dict]:
    """Keep full structure, drop obvious silent segments."""
    silent = load_silent_intervals(path)
    segments = merge_intervals(silent, duration)
    return [{"start_sec": s, "end_sec": e} for s, e in segments]


def select_shorts_segment(path: Path, duration: float) -> list[dict]:
    """Pick a 15–60s highlight from scenes or middle of video."""
    cfg = get_config()
    cs = cfg.get("clip_selector") or {}
    min_d = float(cs.get("shorts_min_duration_sec") or 15)
    max_d = float(cs.get("shorts_max_duration_sec") or 60)
    target = float(cs.get("shorts_target_duration_sec") or 30)

    scenes = scene_detect.load_scenes(path)
    if scenes:
        best = max(scenes, key=lambda s: float(s.get("duration_sec") or 0))
        start = float(best["start_sec"])
        end = float(best["end_sec"])
        seg_len = end - start
        if seg_len > max_d:
            end = start + max_d
        elif seg_len < min_d:
            end = min(start + target, duration)
        return [{"start_sec": start, "end_sec": min(end, duration)}]

    start = max(0.0, (duration - target) / 2)
    end = min(duration, start + target)
    if end - start < min_d:
        end = min(duration, start + min_d)
    return [{"start_sec": start, "end_sec": end}]


def build_clip_plan(path: Path, orientation: str, duration: float) -> dict:
    """Return clip plan dict for long or shorts variant."""
    if orientation == "portrait":
        variant = "shorts"
        segments = select_shorts_segment(path, duration)
    else:
        variant = "long"
        segments = select_long_segments(path, duration)

    total = sum(s["end_sec"] - s["start_sec"] for s in segments)
    return {
        "file": str(path),
        "variant": variant,
        "orientation": orientation,
        "segments": segments,
        "total_keep_sec": round(total, 3),
    }


def save_clip_plan(path: Path, plan: dict) -> Path:
    out = plan_json_path(path, plan["variant"])
    write_json(out, plan)
    return out


def select_clips(path: Path, *, orientation: str, duration: float) -> dict | None:
    log = get_logger("video-agent.clip_selector")
    try:
        plan = build_clip_plan(path, orientation, duration)
        save_clip_plan(path, plan)
        log.info(
            "clip plan %s: %s, %d segment(s), %.1fs keep",
            path.name,
            plan["variant"],
            len(plan["segments"]),
            plan["total_keep_sec"],
        )
        return plan
    except Exception as exc:
        log_error(f"clip_selector.select_clips({path})", exc)
        return None


def load_clip_plan(path: Path, variant: str) -> dict | None:
    p = plan_json_path(path, variant)
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))
