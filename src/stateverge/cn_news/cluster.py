"""Phase 1 lightweight clustering — keyword/time-window rule based.

Not embeddings yet (that's a later-phase upgrade per the architecture doc).
Good enough to answer the one question Phase 1 needs to answer: "is this the
same event as something we already saw in the last few hours?"
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
from datetime import datetime, timedelta, timezone

from stateverge.cn_news.db import get_or_create_event

STOPWORDS = {
    "the", "a", "an", "of", "in", "on", "at", "to", "for", "and", "or", "is", "are",
    "was", "were", "be", "been", "with", "by", "as", "from", "that", "this", "it",
    "its", "his", "her", "their", "will", "has", "have", "had", "after", "over",
    "new", "says", "say", "said", "amid", "into", "than", "but", "not", "no",
}

RECENT_WINDOW = timedelta(hours=6)
SIMILARITY_THRESHOLD = 0.34


def keywords(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z][a-zA-Z'-]{2,}", (text or "").lower())
    return {w for w in words if w not in STOPWORDS}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def _event_id_for(title: str, day: str) -> str:
    return hashlib.sha256(f"{day}||{title.lower()}".encode()).hexdigest()[:20]


def assign_events(con: sqlite3.Connection) -> int:
    """Walk unclustered raw_items, attach each to an existing or new event.

    Returns the number of items newly assigned.
    """
    unclustered = con.execute(
        "SELECT item_id, title, published_at, fetched_at FROM raw_items WHERE event_id IS NULL"
    ).fetchall()
    if not unclustered:
        return 0

    cutoff = (datetime.now(timezone.utc) - RECENT_WINDOW).isoformat()
    recent_events = con.execute(
        "SELECT event_id, title FROM events WHERE updated_at >= ? AND status != 'ARCHIVED'",
        (cutoff,),
    ).fetchall()
    event_kw = {row["event_id"]: (row["title"], keywords(row["title"])) for row in recent_events}

    assigned = 0
    for item in unclustered:
        item_kw = keywords(item["title"])
        best_event, best_score = None, 0.0
        for eid, (_etitle, ekw) in event_kw.items():
            score = jaccard(item_kw, ekw)
            if score > best_score:
                best_event, best_score = eid, score

        if best_event is not None and best_score >= SIMILARITY_THRESHOLD:
            event_id = best_event
        else:
            day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            event_id = _event_id_for(item["title"] or item["item_id"], day)
            get_or_create_event(con, event_id=event_id, title=item["title"] or "(untitled)")
            event_kw[event_id] = (item["title"], item_kw)

        con.execute("UPDATE raw_items SET event_id = ? WHERE item_id = ?", (event_id, item["item_id"]))
        assigned += 1

    return assigned
