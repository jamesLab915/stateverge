"""TITLE from route + time-of-day. Never copy competitor names."""

from __future__ import annotations

from typing import Any


def make_title(opportunity: dict[str, Any], timeline: dict[str, Any], duration_sec: float) -> str:
    mins = max(1, int(round(duration_sec / 60.0)))
    dur = f"{mins} Minutes"
    name = str(opportunity.get("route_name") or "").strip()
    if not name or name.startswith("drive_"):
        name = "NYC"
    # night heuristic from name/why
    blob = (opportunity.get("why_now") or "") + name
    tod = "Night" if "night" in blob.lower() else "Drive"
    if opportunity.get("end_location") and opportunity.get("end_location") != "UNKNOWN":
        place = opportunity.get("end_location")
        return f"POV: {place} {tod} | Real NYC Streets ({dur})"
    return f"POV: {name} | Real NYC {tod} ({dur})"
