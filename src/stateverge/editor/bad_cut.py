"""BAD_CUT risk detection + EVENT_WINDOW protection for narrative units."""

from __future__ import annotations

from typing import Any

EVENT_CORE = {
    "BRIDGE_ENTER", "BRIDGE_EXIT", "BRIDGE_CROSSING",
    "TUNNEL_ENTER", "TUNNEL_EXIT",
    "HIGHWAY_ENTER", "HIGHWAY_EXIT",
    "BOROUGH_CHANGE", "LANDMARK_VISIBLE", "LANDMARK_APPROACH",
}


def build_event_windows(events: list[dict[str, Any]], *, approach_sec: float = 12.0, depart_sec: float = 10.0) -> list[dict[str, Any]]:
    windows = []
    for e in events:
        et = str(e.get("event_type") or "")
        if et not in EVENT_CORE and not et.endswith("_APPROACH"):
            continue
        ts = float(e.get("timestamp") or 0)
        windows.append(
            {
                "event_type": et,
                "location": e.get("location"),
                "approach_start": max(0.0, ts - approach_sec),
                "event_time": ts,
                "depart_end": ts + depart_sec,
                "confidence": e.get("confidence"),
            }
        )
    return windows


def protect_event_windows_on_blocks(
    blocks: list[dict[str, Any]],
    windows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], int]:
    """
    Ensure event windows stay KEEP as continuous narrative units.
    Splits large blocks when only a sub-range intersects a window — never marks a whole film protected.
    """
    if not windows:
        return [dict(b) for b in blocks], 0

    protected = 0
    out: list[dict[str, Any]] = []
    for blk in blocks:
        pieces = [dict(blk)]
        for w in windows:
            wa, wb = float(w["approach_start"]), float(w["depart_end"])
            nxt: list[dict[str, Any]] = []
            for p in pieces:
                ps, pe = float(p["start"]), float(p["end"])
                # no overlap
                if pe <= wa or ps >= wb:
                    nxt.append(p)
                    continue
                # overlap range
                os, oe = max(ps, wa), min(pe, wb)
                # severe low-score REMOVE stays removable
                if p.get("recommended_action") == "REMOVE" and float(p.get("minimum_edit_score") or 0) < 25:
                    p["event_window_note"] = "event_window_but_severe_low_score"
                    nxt.append(p)
                    continue

                # split into before / window / after
                if os > ps + 0.5:
                    left = dict(p)
                    left.update({"start": round(ps, 3), "end": round(os, 3), "duration": round(os - ps, 3)})
                    nxt.append(left)
                mid = dict(p)
                mid.update(
                    {
                        "start": round(os, 3),
                        "end": round(oe, 3),
                        "duration": round(oe - os, 3),
                        "recommended_action": "KEEP",
                        "event_window_protected": True,
                        "keep_for_continuity": True,
                        "reasons": list(p.get("reasons") or []) + [f"EVENT_WINDOW:{w.get('event_type')}"],
                    }
                )
                nxt.append(mid)
                protected += 1
                if pe > oe + 0.5:
                    right = dict(p)
                    right.update({"start": round(oe, 3), "end": round(pe, 3), "duration": round(pe - oe, 3)})
                    # right inherits original action unless it was mid-only
                    nxt.append(right)
            pieces = nxt
        out.extend(pieces)

    # re-id
    for i, b in enumerate(out):
        b["block_id"] = f"b{i:04d}"
    return out, protected


def detect_bad_cut_risks(
    blocks: list[dict[str, Any]],
    *,
    events: list[dict[str, Any]],
    cut_points: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Flag BAD_CUT_RISK on risky boundaries; return (blocks, risks)."""
    risks: list[dict[str, Any]] = []
    out = [dict(b) for b in blocks]

    for i in range(1, len(out)):
        left, right = out[i - 1], out[i]
        if left.get("recommended_action") == right.get("recommended_action"):
            continue
        t = float(right["start"])
        risk_flags = []

        for e in events:
            et = str(e.get("event_type") or "")
            ts = float(e.get("timestamp") or 0)
            if et in EVENT_CORE and abs(ts - t) <= 4:
                risk_flags.append(f"cut_near_{et}")
            if et.endswith("_ENTER") and abs(ts - t) <= 6:
                risk_flags.append("cut_during_entrance")
            if "LANDMARK" in et and abs(ts - t) <= 5:
                risk_flags.append("cut_near_landmark")

        if float(left.get("duration") or 0) < 6 and left.get("recommended_action") in ("KEEP", "REMOVE"):
            risk_flags.append("very_short_left_block")
        if float(right.get("duration") or 0) < 6 and right.get("recommended_action") in ("KEEP", "REMOVE"):
            risk_flags.append("very_short_right_block")

        if (
            float(left.get("motion_consistency") or 0) > 0.7
            and float(right.get("motion_consistency") or 0) > 0.7
            and left.get("road")
            and left.get("road") == right.get("road")
            and left.get("recommended_action") != right.get("recommended_action")
        ):
            if abs(float(left.get("average_edit_score") or 0) - float(right.get("average_edit_score") or 0)) < 12:
                risk_flags.append("cut_in_continuous_motion")

        if risk_flags:
            risk = {
                "timestamp": t,
                "left_block": left.get("block_id"),
                "right_block": right.get("block_id"),
                "flags": risk_flags,
            }
            risks.append(risk)
            out[i]["cut_risk"] = risk_flags
            out[i - 1]["cut_risk_exit"] = risk_flags

            # auto-repair only for short islands / entrance — not entire long REMOVE
            if any(x.startswith("cut_during") or "LANDMARK" in x for x in risk_flags):
                if float(right.get("duration") or 0) <= 20 and float(right.get("minimum_edit_score") or 50) >= 35:
                    if right.get("recommended_action") == "REMOVE":
                        out[i]["recommended_action"] = "KEEP"
                        out[i]["bad_cut_prevented"] = True
                if float(left.get("duration") or 0) <= 20 and float(left.get("minimum_edit_score") or 50) >= 35:
                    if left.get("recommended_action") == "REMOVE":
                        out[i - 1]["recommended_action"] = "KEEP"
                        out[i - 1]["bad_cut_prevented"] = True

    return out, risks
