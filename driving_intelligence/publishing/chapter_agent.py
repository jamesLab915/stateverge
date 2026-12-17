"""Chapters MUST come from ROUTE_TIMELINE. Never invent unseen places."""

from __future__ import annotations

from typing import Any

from driving_intelligence.schemas import UNKNOWN


def _fmt(sec: float) -> str:
    sec = max(0, int(sec))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def make_chapters(timeline: dict[str, Any]) -> str:
    rows = []
    last = None
    for seg in timeline.get("segments") or []:
        loc = str(seg.get("from_location") or UNKNOWN)
        if loc in (UNKNOWN, "", "None"):
            continue
        start = float(seg.get("start_time") or 0)
        if loc == last:
            continue
        last = loc
        rows.append(f"{_fmt(start)} {loc}")
    if not rows:
        return "00:00 Drive\n"
    # YouTube requires 00:00 first chapter
    if not rows[0].startswith("00:00") and not rows[0].startswith("0:00"):
        rows.insert(0, "00:00 Drive")
    return "\n".join(rows) + "\n"


def make_tags(opportunity: dict[str, Any], pois: list[dict[str, Any]]) -> list[str]:
    tags = ["NYC", "driving", "POV", "StateVerge", "4K"]
    for w in str(opportunity.get("route_name") or "").replace("→", " ").split():
        if w and w != UNKNOWN:
            tags.append(w)
    for p in pois:
        if p.get("name"):
            tags.append(str(p["name"]))
    # unique preserve
    seen = set()
    out = []
    for t in tags:
        k = t.lower()
        if k in seen:
            continue
        seen.add(k)
        out.append(t)
    return out[:25]
