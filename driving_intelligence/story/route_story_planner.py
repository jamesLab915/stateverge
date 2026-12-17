"""ROUTE_STORY_PLAN — agent may drop phases; template is a default, not a law."""

from __future__ import annotations

from typing import Any

PHASES = (
    "INTRO",
    "ROUTE_SETUP",
    "DEPARTURE",
    "NEIGHBORHOOD",
    "LANDMARK",
    "TRANSITION",
    "HIGHLIGHT",
    "DESTINATION",
    "OUTRO",
)


def plan_story(
    *,
    opportunity: dict[str, Any],
    timeline: dict[str, Any],
    scenes: list[dict[str, Any]],
    pois: list[dict[str, Any]],
    target_duration: float,
    style: str = "DRIVE_ONLY",
) -> dict[str, Any]:
    segs = list(timeline.get("segments") or [])
    total = float(opportunity.get("estimated_final_duration") or opportunity.get("source_duration") or 0)
    target = min(float(target_duration or total), total or target_duration)

    # Map route labels onto flexible phases
    labels = [s.get("from_location") for s in segs]
    has_landmark = bool(pois) or any(s.get("bridge") or s.get("tunnel") for s in scenes)
    phases: list[dict[str, Any]] = []

    def add(name: str, t0: float, t1: float, note: str, required: bool = False) -> None:
        if t1 <= t0:
            return
        phases.append({
            "phase": name,
            "start": round(t0, 2),
            "end": round(t1, 2),
            "duration": round(t1 - t0, 2),
            "note": note,
            "required": required,
        })

    t_end = total or (scenes[-1]["end_time"] if scenes else 0)
    if t_end <= 0:
        return {"schema": "ROUTE_STORY_PLAN_v3", "style": style, "phases": [], "structure_locked": False}

    intro_end = min(25.0, t_end * 0.04)
    add("INTRO", 0, intro_end, "title / map / establish vehicle", required=True)
    setup_end = min(intro_end + 40.0, t_end * 0.10)
    add("ROUTE_SETUP", intro_end, setup_end, f"where we are going: {opportunity.get('route_name')}")
    add("DEPARTURE", setup_end, min(setup_end + 60, t_end * 0.18), "leave origin")

    mid0 = t_end * 0.18
    mid1 = t_end * 0.72
    if has_landmark:
        add("NEIGHBORHOOD", mid0, mid0 + (mid1 - mid0) * 0.35, "street fabric")
        add("LANDMARK", mid0 + (mid1 - mid0) * 0.35, mid0 + (mid1 - mid0) * 0.55, "sourced POI if evidence exists")
        add("TRANSITION", mid0 + (mid1 - mid0) * 0.55, mid0 + (mid1 - mid0) * 0.72, "borough/road change")
        add("HIGHLIGHT", mid0 + (mid1 - mid0) * 0.72, mid1, "highest visual/route value")
    else:
        add("NEIGHBORHOOD", mid0, mid1, "continuous drive — no confirmed landmark; do not invent")
        # skip LANDMARK phase when no evidence

    dest0 = mid1
    dest1 = min(t_end, max(dest0 + 30, t_end - 20))
    add("DESTINATION", dest0, dest1, str(opportunity.get("end_location") or "UNKNOWN"))
    add("OUTRO", dest1, t_end, "hold last road; fade", required=True)

    return {
        "schema": "ROUTE_STORY_PLAN_v3",
        "style": style,
        "route_candidate_id": opportunity.get("route_candidate_id"),
        "route_name": opportunity.get("route_name"),
        "target_duration_sec": round(target, 1),
        "source_duration_sec": round(total, 1),
        "structure_locked": False,
        "phases": phases,
        "labels_present": [x for x in labels if x],
        "poi_count": len(pois),
        "rules": {
            "geo_is_context_not_keep": True,
            "no_invented_places": True,
            "long_natural_shots": True,
        },
    }
