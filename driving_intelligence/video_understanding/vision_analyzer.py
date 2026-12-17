"""Local vision: quality + lighting/weather heuristics from sampled frames."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from driving_intelligence.backends import vision_analyze_frame, vlm_describe


def analyze_frames(frames: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for fr in frames:
        fp = Path(str(fr.get("frame_path") or ""))
        q = vision_analyze_frame(fp) if fp.is_file() else {"status": "NOT_AVAILABLE"}
        lighting = _lighting(q)
        weather = _weather_from_quality(q)
        vlm = vlm_describe(fp)
        row = dict(fr)
        row["vision"] = q
        row["lighting"] = lighting
        row["weather_guess"] = weather
        row["vlm"] = {"status": vlm.get("status"), "text": vlm.get("text")}
        out.append(row)
    return out


def _lighting(q: dict[str, Any]) -> str:
    dark = float(q.get("darkness") or 50)
    if dark >= 70:
        return "night"
    if dark >= 55:
        return "dusk"
    if dark <= 25:
        return "bright_day"
    return "day"


def _weather_from_quality(q: dict[str, Any]) -> str:
    """Heuristic only — not a weather model. Evidence kind=HEURISTIC."""
    sharp = float(q.get("sharpness") or 50)
    dark = float(q.get("darkness") or 40)
    if sharp < 28 and dark > 50:
        return "possible_rain_or_low_contrast"
    return "unknown"
