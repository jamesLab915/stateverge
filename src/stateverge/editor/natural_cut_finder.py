"""Natural cut finder — prefer semantic boundaries over 5s grid."""

from __future__ import annotations

from typing import Any


def find_natural_cut_points(
    *,
    blocks: list[dict[str, Any]],
    events: list[dict[str, Any]],
    segments: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Propose cut points at route/story/quality boundaries.
    Final cuts may leave the 5s analysis grid.
    """
    points: list[dict[str, Any]] = []

    # Block boundaries that are KEEP→REMOVE or REMOVE→KEEP
    for i in range(1, len(blocks)):
        a, b = blocks[i - 1], blocks[i]
        if a.get("recommended_action") == b.get("recommended_action"):
            continue
        t = float(b["start"])
        reason = "block_boundary"
        # snap toward nearby route event if within 8s
        for e in events:
            et = float(e.get("timestamp") or 0)
            if abs(et - t) <= 8:
                t = et
                reason = f"route_event:{e.get('event_type')}"
                break
        # snap to stationary / low motion segment edge nearby
        for s in segments:
            if abs(float(s.get("start_time") or 0) - t) <= 6 and float(s.get("stationary_probability") or 0) >= 55:
                t = float(s["start_time"])
                reason = "near_stationary"
                break
        points.append(
            {
                "timestamp": round(t, 3),
                "from_block": a.get("block_id"),
                "to_block": b.get("block_id"),
                "reason": reason,
                "left_action": a.get("recommended_action"),
                "right_action": b.get("recommended_action"),
            }
        )

    # Also mark event boundaries as preferred natural cuts when entering/leaving REMOVE
    for e in events:
        et = str(e.get("event_type") or "")
        if et.endswith("_ENTER") or et.endswith("_EXIT") or et in ("BOROUGH_CHANGE", "ROAD_CHANGE"):
            points.append(
                {
                    "timestamp": round(float(e.get("timestamp") or 0), 3),
                    "from_block": None,
                    "to_block": None,
                    "reason": f"preferred_event_cut:{et}",
                    "left_action": None,
                    "right_action": None,
                }
            )

    # dedupe close points
    points.sort(key=lambda p: p["timestamp"])
    out: list[dict[str, Any]] = []
    for p in points:
        if out and abs(out[-1]["timestamp"] - p["timestamp"]) < 1.5:
            # prefer event-based reason
            if "event" in str(p.get("reason")):
                out[-1] = p
            continue
        out.append(p)
    return out


def apply_natural_cuts_to_blocks(
    blocks: list[dict[str, Any]],
    cut_points: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Adjust block start/end slightly toward natural cut points (max ±6s)."""
    out = [dict(b) for b in blocks]
    for i in range(1, len(out)):
        boundary = float(out[i]["start"])
        best = None
        for p in cut_points:
            if abs(float(p["timestamp"]) - boundary) <= 6:
                best = p
                break
        if not best:
            continue
        t = float(best["timestamp"])
        # move shared boundary
        if t >= float(out[i - 1]["start"]) + 3 and t <= float(out[i]["end"]) - 3:
            out[i - 1]["end"] = round(t, 3)
            out[i - 1]["duration"] = round(out[i - 1]["end"] - out[i - 1]["start"], 3)
            out[i]["start"] = round(t, 3)
            out[i]["duration"] = round(out[i]["end"] - out[i]["start"], 3)
            out[i]["natural_cut"] = best.get("reason")
            out[i - 1]["natural_cut_exit"] = best.get("reason")
    return out
