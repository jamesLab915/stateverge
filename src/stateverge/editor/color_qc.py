"""Color / image consistency QC — detect only in v1 (no aggressive grade)."""

from __future__ import annotations

from typing import Any


def color_qc_segments(segments: list[dict[str, Any]]) -> dict[str, Any]:
    """Flag exposure/WB mismatches between adjacent KEEP segments."""
    kept = [s for s in segments if s.get("decision") in ("KEEP", "SHORTEN", "PROTECTED")]
    flags: list[dict[str, Any]] = []
    for i in range(1, len(kept)):
        a, b = kept[i - 1], kept[i]
        ea = float(a.get("exposure") or 50)
        eb = float(b.get("exposure") or 50)
        da = float(a.get("darkness") or 40)
        db = float(b.get("darkness") or 40)
        if abs(ea - eb) >= 35:
            flags.append(
                {
                    "type": "exposure_mismatch",
                    "from": a["segment_id"],
                    "to": b["segment_id"],
                    "delta": round(abs(ea - eb), 2),
                    "action": "soft_match_at_render",
                }
            )
        if abs(da - db) >= 40:
            flags.append(
                {
                    "type": "contrast_or_darkness_mismatch",
                    "from": a["segment_id"],
                    "to": b["segment_id"],
                    "delta": round(abs(da - db), 2),
                    "action": "soft_match_at_render",
                }
            )
        if float(b.get("darkness") or 0) >= 92:
            flags.append({"type": "extreme_darkness", "segment_id": b["segment_id"], "action": "review"})
        if float(b.get("exposure") or 50) >= 95:
            flags.append({"type": "extreme_highlights", "segment_id": b["segment_id"], "action": "review"})

    return {
        "ok": len([f for f in flags if f.get("action") == "review"]) == 0,
        "aggressive_grade": False,
        "preserve_authentic_look": True,
        "oversaturation_forbidden": True,
        "flags": flags[:50],
        "flag_count": len(flags),
    }
