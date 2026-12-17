"""GEO_STORY_VALUE — narrative role on the route, NOT fame → KEEP."""

from __future__ import annotations

from typing import Any

from stateverge.editor.story_arc import story_phase_at

# Event types that carry journey narrative weight
_NARRATIVE_EVENTS = {
    "BRIDGE_APPROACH": 0.8,
    "BRIDGE_ENTER": 0.9,
    "BRIDGE_CROSSING": 1.0,
    "BRIDGE_EXIT": 0.7,
    "TUNNEL_APPROACH": 0.8,
    "TUNNEL_ENTER": 0.9,
    "TUNNEL_EXIT": 0.7,
    "HIGHWAY_ENTER": 0.65,
    "HIGHWAY_EXIT": 0.65,
    "BOROUGH_CHANGE": 0.75,
    "CITY_CHANGE": 0.75,
    "LANDMARK_APPROACH": 0.7,
    "LANDMARK_VISIBLE": 0.85,
    "LANDMARK_PASS": 0.55,
    "DESTINATION_APPROACH": 0.7,
    "START": 0.5,
    "END": 0.5,
    "ROAD_CHANGE": 0.45,
}


def geo_story_value_for_segment(
    seg: dict[str, Any],
    *,
    events: list[dict[str, Any]],
    arc: dict[str, Any],
) -> dict[str, Any]:
    """
    0–1 narrative value on *this journey*.
    Ordinary Manhattan street ≈ 0.3; bridge crossing + skyline ≈ 1.0.
    Famous place alone does NOT force high value without event/arc role.
    """
    mid = (float(seg.get("start_time") or 0) + float(seg.get("end_time") or 0)) / 2.0
    phase = story_phase_at(arc, mid)

    # Base by story phase (context, not fame)
    base = {
        "ORIGIN": 0.45,
        "TRAVEL": 0.30,
        "APPROACH": 0.70,
        "TRANSITION": 0.80,
        "HIGHLIGHT": 0.95,
        "DEPARTURE": 0.70,
        "DESTINATION": 0.75,
    }.get(phase, 0.30)

    # Nearby route events boost
    near = [
        e for e in events
        if abs(float(e.get("timestamp") or 0) - mid) <= 25.0
    ]
    event_boost = 0.0
    event_hits = []
    for e in near:
        et = str(e.get("event_type") or "")
        if et in _NARRATIVE_EVENTS:
            event_boost = max(event_boost, float(_NARRATIVE_EVENTS[et]))
            event_hits.append(et)

    # If only a weak place label with no event, stay near base (ordinary street)
    loc = str(seg.get("location") or seg.get("borough") or "")
    if loc and loc != "UNKNOWN" and not event_hits and phase == "TRAVEL":
        value = min(0.35, base)  # ordinary named street
        reason = "ordinary_route_context"
    else:
        value = max(base, event_boost)
        reason = f"phase={phase}" + (f"; events={','.join(event_hits[:3])}" if event_hits else "")

    # UNKNOWN geo is fine — still can be TRAVEL narrative
    if str(seg.get("location") or "UNKNOWN") == "UNKNOWN" and phase == "TRAVEL":
        value = min(value, 0.30)
        reason = "unknown_travel_context"

    value = max(0.0, min(1.0, value))
    return {
        "geo_story_value": round(value, 3),
        "story_phase": phase,
        "geo_story_reason": reason,
        "nearby_route_events": event_hits[:5],
    }


def apply_geo_story_values(
    segments: list[dict[str, Any]],
    *,
    events: list[dict[str, Any]],
    arc: dict[str, Any],
) -> list[dict[str, Any]]:
    out = []
    for seg in segments:
        s = dict(seg)
        s.update(geo_story_value_for_segment(s, events=events, arc=arc))
        out.append(s)
    return out
