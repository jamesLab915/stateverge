"""Continuity protection driven by ROUTE EVENTS / story role — not famous-place KEEP."""

from __future__ import annotations

from typing import Any

PROTECT_EVENTS = {
    "BRIDGE_APPROACH", "BRIDGE_ENTER", "BRIDGE_EXIT",
    "TUNNEL_APPROACH", "TUNNEL_ENTER", "TUNNEL_EXIT",
    "HIGHWAY_ENTER", "HIGHWAY_EXIT",
    "BOROUGH_CHANGE", "CITY_CHANGE",
    "LANDMARK_APPROACH", "DESTINATION_APPROACH",
    "START", "END",
}


def _severe_technical_failure(seg: dict[str, Any]) -> bool:
    """Famous/narrative place still may REMOVE if unusable."""
    if float(seg.get("blur") or 0) >= 85:
        return True
    if float(seg.get("shake") or 0) >= 80:
        return True
    if float(seg.get("exposure") or 50) <= 12:
        return True
    if float(seg.get("darkness") or 0) >= 92:
        return True
    if float(seg.get("stationary_probability") or 0) >= 80 and float(seg.get("duration") or 0) >= 40:
        return True
    return False


def apply_route_continuity_protection(
    segments: list[dict[str, Any]],
    *,
    events: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Mark KEEP_FOR_CONTINUITY near route narrative events.
    Does NOT mean location fame → KEEP.
    Severe technical failure still allows REMOVE.
    """
    out = [dict(s) for s in segments]
    for i, seg in enumerate(out):
        mid = (float(seg.get("start_time") or 0) + float(seg.get("end_time") or 0)) / 2.0
        near_events = [
            e for e in events
            if e.get("event_type") in PROTECT_EVENTS
            and abs(float(e.get("timestamp") or 0) - mid) <= 18.0
        ]
        story_v = float(seg.get("geo_story_value") or 0)
        phase = str(seg.get("story_phase") or "")

        needs = bool(near_events) or (story_v >= 0.7 and phase in ("APPROACH", "TRANSITION", "HIGHLIGHT", "DEPARTURE", "DESTINATION", "ORIGIN"))
        if not needs:
            continue

        if _severe_technical_failure(seg):
            reasons = list(seg.get("reasons") or [])
            reasons.append("continuity_candidate_but_severe_technical→allow_REMOVE")
            out[i]["reasons"] = reasons
            out[i]["continuity_protected"] = False
            out[i]["keep_for_continuity"] = False
            continue

        reasons = list(seg.get("reasons") or [])
        etypes = [e.get("event_type") for e in near_events]
        reasons.append("KEEP_FOR_CONTINUITY")
        if etypes:
            reasons.append("route_events:" + ",".join(str(x) for x in etypes[:3]))
        reasons.append(f"geo_story_value={story_v:.2f}")
        out[i]["reasons"] = list(dict.fromkeys(reasons))
        out[i]["keep_for_continuity"] = True
        out[i]["continuity_protected"] = True
        # Prefer PROTECTED / KEEP_FOR_CONTINUITY over REMOVE; SHORTEN ok if mid score
        if out[i].get("decision") == "REMOVE":
            if float(seg.get("edit_score") or 0) < 40:
                out[i]["decision"] = "SHORTEN"
                out[i]["shorten_to_sec"] = min(float(seg.get("duration") or 5), 6.0)
                out[i]["reasons"].append("continuity_shorten_low_score")
            else:
                out[i]["decision"] = "PROTECTED"
                out[i]["reasons"].append("KEEP_FOR_CONTINUITY_override_remove")
        elif out[i].get("decision") in (None, "SHORTEN") and story_v >= 0.85:
            out[i]["decision"] = "PROTECTED"
    return out
