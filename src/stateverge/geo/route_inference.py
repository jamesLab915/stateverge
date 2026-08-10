"""Route continuity — suppress impossible geographic jumps."""

from __future__ import annotations

from typing import Any

from stateverge.geo.confidence import clamp

# Adjacent borough graph (simplified)
_ADJ = {
    "Manhattan": {"Brooklyn", "Queens", "Bronx", "New Jersey", "Manhattan"},
    "Brooklyn": {"Manhattan", "Queens", "Staten Island", "Brooklyn"},
    "Queens": {"Manhattan", "Brooklyn", "Bronx", "Queens"},
    "Bronx": {"Manhattan", "Queens", "Bronx"},
    "Staten Island": {"Brooklyn", "New Jersey", "Staten Island"},
    "New Jersey": {"Manhattan", "Staten Island", "New Jersey"},
}


def enforce_continuity(segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len(segments) < 2:
        return segments
    out: list[dict[str, Any]] = []
    prev_b = None
    for seg in sorted(segments, key=lambda s: float(s.get("start_sec") or 0)):
        s = dict(seg)
        b = s.get("borough")
        if prev_b and b and b != prev_b:
            adj = _ADJ.get(str(prev_b), {prev_b})
            if b not in adj:
                # impossible jump without strong GPS
                ev = s.get("evidence") or {}
                has_gps = bool(ev.get("gps"))
                if not has_gps:
                    s["confidence"] = clamp(float(s.get("confidence") or 0) * 0.4)
                    s["borough"] = None  # drop hard claim
                    s["evidence"] = {**ev, "continuity_violation": f"{prev_b}->{b}"}
                else:
                    s["confidence"] = clamp(float(s.get("confidence") or 0) * 0.85)
        if s.get("borough"):
            prev_b = s["borough"]
        out.append(s)
    return out


def merge_adjacent(segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge consecutive segments with same road/borough."""
    if not segments:
        return []
    segs = sorted(segments, key=lambda s: float(s.get("start_sec") or 0))
    merged = [dict(segs[0])]
    for s in segs[1:]:
        cur = merged[-1]
        same = (
            cur.get("borough") == s.get("borough")
            and cur.get("road") == s.get("road")
            and cur.get("route_number") == s.get("route_number")
            and cur.get("bridge") == s.get("bridge")
            and cur.get("tunnel") == s.get("tunnel")
        )
        if same and float(s.get("start_sec") or 0) <= float(cur.get("end_sec") or 0) + 45:
            cur["end_sec"] = max(float(cur.get("end_sec") or 0), float(s.get("end_sec") or 0))
            cur["confidence"] = clamp((float(cur.get("confidence") or 0) + float(s.get("confidence") or 0)) / 2)
        else:
            merged.append(dict(s))
    return merged
