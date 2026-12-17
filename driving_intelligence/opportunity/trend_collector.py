"""Trend / demand interfaces. UNKNOWN allowed. Never invent numbers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from driving_intelligence.config import repo_root


def _kind(ok: bool, heuristic: bool = False) -> str:
    if ok:
        return "REAL_SIGNAL"
    if heuristic:
        return "HEURISTIC"
    return "UNKNOWN"


def collect_youtube_signal() -> dict[str, Any]:
    """Use driving_value queue labels (views_7d) if present — not scraped trends."""
    path = repo_root() / "data" / "driving_value" / "recommended_long_queue.json"
    if not path.is_file():
        return {"kind": "UNKNOWN", "reason": "recommended_long_queue.json missing", "items": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"kind": "UNKNOWN", "reason": repr(exc), "items": []}
    items = []
    for it in (data.get("items") or [])[:40]:
        lab = it.get("label") or {}
        views = lab.get("views_7d")
        items.append({
            "path": it.get("path"),
            "score": it.get("score"),
            "views_7d": views if isinstance(views, (int, float)) else None,
            "time_bucket": it.get("time_bucket"),
            "duration_sec": it.get("duration_sec"),
        })
    has_views = any(x.get("views_7d") is not None for x in items)
    return {
        "kind": _kind(has_views),
        "source": str(path),
        "n": len(items),
        "items": items,
        "note": "channel outcome labels from driving_value engine; not YouTube Search API demand",
    }


def collect_search_signal() -> dict[str, Any]:
    return {
        "kind": "UNKNOWN",
        "reason": "no search API configured for V1",
        "queries": [],
    }


def collect_seasonality() -> dict[str, Any]:
    """Calendar heuristic only — not a demand forecast number."""
    from datetime import datetime

    month = datetime.now().month
    tags = []
    if month in (11, 12, 1):
        tags.append("winter_lights")
    if month in (6, 7, 8):
        tags.append("summer_tourism")
    if month in (9, 10):
        tags.append("fall")
    return {
        "kind": "HEURISTIC",
        "month": month,
        "tags": tags,
        "note": "calendar buckets only; no search volume",
    }


def collect_channel_signal() -> dict[str, Any]:
    try:
        from stateverge.autonomous.youtube_analytics import DATA_SOURCE
        # Do not call live API in MVP unless already cached
        cache = repo_root() / "data" / "autonomous"
        has = cache.is_dir() and any(cache.glob("**/*.json"))
        return {
            "kind": "UNKNOWN" if not has else "REAL_SIGNAL",
            "data_source_label": DATA_SOURCE,
            "note": "live Analytics API not invoked in V3 MVP make --auto",
        }
    except Exception as exc:
        return {"kind": "UNKNOWN", "error": repr(exc)}
