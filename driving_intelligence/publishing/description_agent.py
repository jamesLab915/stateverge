"""Description from timeline + sourced POIs only."""

from __future__ import annotations

from typing import Any


def make_description(
    opportunity: dict[str, Any],
    timeline: dict[str, Any],
    pois: list[dict[str, Any]],
    chapters: str,
) -> str:
    lines = [
        "Real driving footage. Edited for route continuity — not a random montage.",
        "",
        f"Route: {opportunity.get('route_name')}",
    ]
    if opportunity.get("start_location"):
        lines.append(f"From: {opportunity['start_location']}")
    if opportunity.get("end_location"):
        lines.append(f"Toward: {opportunity['end_location']}")
    if pois:
        lines.append("")
        lines.append("Places with evidence in this cut (sourced knowledge, not invented):")
        for p in pois[:8]:
            url = (p.get("source_urls") or ["-"])[0]
            lines.append(f"- {p.get('name')} — {url}")
    gps = (timeline.get("gps_status") or "NO_GPS")
    lines += ["", f"GPS: {gps}", ""]
    if chapters.strip():
        lines += ["Chapters", chapters.strip(), ""]
    lines += [
        "StateVerge Autonomous Driving Content Agent V3",
        "Original video files were not modified.",
    ]
    return "\n".join(lines) + "\n"
