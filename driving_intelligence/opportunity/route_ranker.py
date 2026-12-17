"""Rank route candidates. Famous POI is context, not automatic MAKE."""

from __future__ import annotations

from typing import Any


def rank(cands: list[dict[str, Any]]) -> list[dict[str, Any]]:
    scored = []
    for c in cands:
        score = float(c.get("route_score") or 0)
        scored.append((score, c))
    scored.sort(key=lambda x: -x[0])
    out = []
    for i, (_, c) in enumerate(scored):
        row = dict(c)
        row["rank"] = i + 1
        if i == 0 and float(row.get("route_score") or 0) >= 55:
            row["recommendation"] = "MAKE"
        elif float(row.get("route_score") or 0) >= 35:
            row["recommendation"] = "WATCH"
        else:
            row["recommendation"] = "SKIP"
        out.append(row)
    return out
