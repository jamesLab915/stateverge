"""Motion heuristics — wrap editor priors; optional frame-diff if 2+ frames exist."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def analyze_motion(
    *,
    duration: float,
    scene_type: str | None = None,
    frames: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    try:
        from stateverge.editor.motion_analyzer import estimate_motion

        prior = estimate_motion(duration=duration, scene_type=scene_type, geo_road=None)
    except Exception:
        prior = {"motion_score": 50.0, "vehicle_motion": 50.0, "stationary_probability": 30.0}

    diff = _frame_diff(frames or [])
    camera = "unknown"
    vehicle = "unknown"
    if diff is not None:
        if diff < 4:
            camera = "stable_or_stopped"
            vehicle = "stopped_or_slow"
            prior["stationary_probability"] = min(90.0, prior["stationary_probability"] + 25)
        elif diff > 18:
            camera = "moving"
            vehicle = "moving"
            prior["motion_score"] = min(95.0, prior["motion_score"] + 10)
        else:
            camera = "moderate"
            vehicle = "moderate"
        prior["frame_diff_mean"] = round(diff, 3)
        prior["evidence_kind"] = "HEURISTIC"
    else:
        prior["frame_diff_mean"] = None
        prior["evidence_kind"] = "HEURISTIC"
        prior["note"] = "optical_flow_not_available"
    prior["camera_motion"] = camera
    prior["vehicle_motion_label"] = vehicle
    return prior


def _frame_diff(frames: list[dict[str, Any]]) -> float | None:
    paths = [Path(str(f.get("frame_path") or "")) for f in frames if f.get("frame_path")]
    paths = [p for p in paths if p.is_file()]
    if len(paths) < 2:
        return None
    try:
        from PIL import Image, ImageChops, ImageStat

        vals: list[float] = []
        prev = Image.open(paths[0]).convert("L").resize((160, 90))
        for p in paths[1:6]:
            im = Image.open(p).convert("L").resize((160, 90))
            diff = ImageChops.difference(prev, im)
            vals.append(float(ImageStat.Stat(diff).mean[0]))
            prev = im
        return sum(vals) / len(vals) if vals else None
    except Exception:
        return None
