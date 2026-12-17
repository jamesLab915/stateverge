"""Driving long-form edit grammar — chronological route + optional cold open."""

from __future__ import annotations

from typing import Any

PHASES = (
    "COLD_OPEN",
    "START",
    "ESTABLISHING",
    "ROUTE",
    "TRANSITION",
    "HIGHLIGHT",
    "BREATHING",
    "DESTINATION",
    "OUTRO",
)


def assign_grammar(
    segments: list[dict[str, Any]],
    *,
    cold_open: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Assign phases while preserving true chronological order for the main journey.
    Cold open may reference a later highlight (same video only).
    """
    kept = [s for s in segments if s.get("decision") in ("KEEP", "SHORTEN", "PROTECTED")]
    n = len(kept)
    timeline: list[dict[str, Any]] = []

    if cold_open:
        timeline.append(
            {
                "phase": "COLD_OPEN",
                "segment_id": cold_open.get("segment_id"),
                "start_time": cold_open.get("start_time"),
                "end_time": cold_open.get("end_time"),
                "note": "teaser from later highlight; then return to journey start",
            }
        )

    for i, seg in enumerate(kept):
        if i == 0:
            phase = "START"
        elif i == 1:
            phase = "ESTABLISHING"
        elif i >= n - 2 and i == n - 1:
            phase = "OUTRO"
        elif i >= n - 2:
            phase = "DESTINATION"
        elif seg.get("decision") == "PROTECTED" or float(seg.get("interest_score") or 0) >= 75:
            phase = "HIGHLIGHT" if float(seg.get("interest_score") or 0) >= 75 else "TRANSITION"
        elif float(seg.get("edit_score") or 0) < 50:
            phase = "BREATHING"
        elif str(seg.get("scene_type") or "") in ("bridge", "tunnel", "intersection"):
            phase = "TRANSITION"
        else:
            phase = "ROUTE"

        timeline.append(
            {
                "phase": phase,
                "segment_id": seg["segment_id"],
                "start_time": seg["start_time"],
                "end_time": seg["end_time"],
                "decision": seg.get("decision"),
                "chronological": True,
            }
        )

    return {
        "grammar": "stateverge_driving_long_v1",
        "phases": list(PHASES),
        "cold_open": cold_open,
        "timeline": timeline,
        "rules": {
            "main_route_chronological": True,
            "no_fake_continuous_route": True,
            "cold_open_same_video_only": True,
        },
    }
