"""Motion / stationary heuristics for driving footage."""

from __future__ import annotations

from typing import Any


def estimate_motion(*, duration: float, scene_type: str | None, geo_road: str | None) -> dict[str, float]:
    """Explainable priors — optical flow NOT AVAILABLE in v1."""
    stationary = 15.0
    motion = 55.0
    vehicle = 60.0
    st = (scene_type or "").lower()
    if st in ("parking", "intersection"):
        stationary = 55.0
        motion = 30.0
        vehicle = 25.0
    elif st in ("highway", "bridge", "tunnel"):
        stationary = 8.0
        motion = 75.0
        vehicle = 80.0
    elif st in ("traffic",):
        stationary = 40.0
        motion = 35.0
        vehicle = 40.0
    if duration >= 20 and st in ("street", "city", ""):
        # long uniform window → mild stationary risk
        stationary = min(70.0, stationary + 10.0)
        motion = max(20.0, motion - 8.0)
    return {
        "motion_score": round(motion, 2),
        "vehicle_motion": round(vehicle, 2),
        "stationary_probability": round(stationary, 2),
    }
