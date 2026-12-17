"""Aggregate visual quality for a scene window from sampled frames."""

from __future__ import annotations

from typing import Any


def aggregate_quality(frame_rows: list[dict[str, Any]]) -> dict[str, Any]:
    qs = [r.get("vision") or {} for r in frame_rows]
    qs = [q for q in qs if q.get("status") == "OK" or q.get("visual_quality") is not None]
    if not qs:
        return {
            "visual_quality": None,
            "sharpness": None,
            "exposure": None,
            "stability": None,
            "evidence_kind": "UNKNOWN",
            "n_frames": 0,
        }

    def mean(key: str) -> float:
        xs = [float(q[key]) for q in qs if q.get(key) is not None]
        return round(sum(xs) / len(xs), 2) if xs else 0.0

    visual = mean("visual_quality")
    sharp = mean("sharpness")
    exposure = mean("exposure")
    shake = mean("shake")
    stability = round(max(0.0, 100.0 - shake), 2)
    return {
        "visual_quality": visual,
        "sharpness": sharp,
        "exposure": exposure,
        "stability": stability,
        "darkness": mean("darkness"),
        "blur": mean("blur"),
        "evidence_kind": "HEURISTIC",
        "n_frames": len(qs),
    }


def usable_ratio(scenes: list[dict[str, Any]], *, min_quality: float = 35.0) -> float:
    if not scenes:
        return 0.0
    dur = sum(float(s.get("duration") or 0) for s in scenes)
    good = sum(
        float(s.get("duration") or 0)
        for s in scenes
        if float(s.get("visual_quality") or 0) >= min_quality
    )
    return round(good / max(1.0, dur), 3)
