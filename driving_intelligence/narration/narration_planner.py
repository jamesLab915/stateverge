"""Short, location-aware, timing-aware narration. Coverage cap 20–40%."""

from __future__ import annotations

from typing import Any


def plan_narration(
    *,
    story: dict[str, Any],
    scenes: list[dict[str, Any]],
    pois: list[dict[str, Any]],
    coverage_max: float = 0.35,
    style: str = "DRIVE_ONLY",
) -> dict[str, Any]:
    if style == "DRIVE_ONLY":
        return {
            "schema": "NARRATION_PLAN_v3",
            "style": style,
            "cues": [],
            "coverage_max": coverage_max,
            "note": "DRIVE_ONLY: no spoken narration; titles/map only",
        }
    cues: list[dict[str, Any]] = []
    poi_by_id = {p["poi_id"]: p for p in pois}
    for sc in scenes:
        for pid in sc.get("poi_ids") or []:
            poi = poi_by_id.get(pid)
            if not poi:
                continue
            facts = [f for f in (poi.get("narration_facts") or []) if f.get("source_urls")]
            if not facts:
                continue
            start = float(sc["start_time"]) + 2.0
            end = min(float(sc["end_time"]) - 0.5, start + 8.0)
            if end <= start:
                continue
            cues.append({
                "scene_id": sc["scene_id"],
                "poi_id": pid,
                "start": round(start, 2),
                "end": round(end, 2),
                "text": facts[0]["text"],
                "source_urls": facts[0]["source_urls"],
            })
    total = max((float(s.get("end_time") or 0) for s in scenes), default=1.0)
    cov = sum(c["end"] - c["start"] for c in cues) / max(1.0, total)
    # trim to coverage cap
    while cues and cov > coverage_max:
        cues.pop()
        cov = sum(c["end"] - c["start"] for c in cues) / max(1.0, total)
    return {
        "schema": "NARRATION_PLAN_v3",
        "style": style,
        "cues": cues,
        "coverage": round(cov, 3),
        "coverage_max": coverage_max,
    }
