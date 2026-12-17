"""Phase 1 rule-based storyline tagging.

A storyline is a long-running narrative thread (weeks/months) made of many
events. Tagging here is a keyword heuristic (AND-of-ORs across keyword
groups) — a first pass meant for human review, not a final editorial call.
Real semantic linking is a later-phase upgrade, same as event clustering.
"""
from __future__ import annotations

import json
import sqlite3

from stateverge.cn_news.db import active_storylines, tag_event_storyline


def _matches(title: str, keyword_groups: list[list[str]]) -> bool:
    t = (title or "").lower()
    if not keyword_groups:
        return False
    return all(any(kw in t for kw in group) for group in keyword_groups)


def tag_new_events(con: sqlite3.Connection) -> int:
    """Tag any untagged event against every active storyline. Returns count tagged."""
    storylines = active_storylines(con)
    if not storylines:
        return 0

    rows = con.execute("SELECT event_id, title FROM events WHERE storyline_id IS NULL").fetchall()
    tagged = 0
    for row in rows:
        for sl in storylines:
            groups = json.loads(sl["keywords_json"])
            if _matches(row["title"], groups):
                tag_event_storyline(con, event_id=row["event_id"], storyline_id=sl["storyline_id"])
                tagged += 1
                break  # first matching storyline wins for Phase 1
    return tagged
