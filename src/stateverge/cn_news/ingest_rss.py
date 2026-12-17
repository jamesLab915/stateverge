"""RSS ingestion for StatevergeCN Phase 1 — tier1 (official) and tier2 (media)."""
from __future__ import annotations

import hashlib
import sqlite3
import sys
from pathlib import Path

import feedparser
import requests

from stateverge.cn_news.db import insert_raw_item, item_exists, record_source_health

USER_AGENT = "StatevergeCN-Ingest/1.0 (+https://x.com/StatevergeCN)"
TIMEOUT_SEC = 15


def _hash(*parts: str) -> str:
    return hashlib.sha256("||".join(parts).encode("utf-8", "ignore")).hexdigest()[:32]


def fetch_one(con: sqlite3.Connection, *, source_id: str, url: str) -> tuple[bool, int]:
    """Returns (ok, items_inserted). Records health regardless of outcome."""
    try:
        resp = requests.get(url, timeout=TIMEOUT_SEC, headers={"User-Agent": USER_AGENT})
        status = resp.status_code
        if status >= 400:
            record_source_health(con, source_id=source_id, ok=False, http_status=status,
                                  items_fetched=0, error=f"http_{status}")
            return False, 0
        parsed = feedparser.parse(resp.content)
    except requests.RequestException as exc:
        record_source_health(con, source_id=source_id, ok=False, http_status=None,
                              items_fetched=0, error=str(exc)[:300])
        return False, 0

    inserted = 0
    for entry in parsed.entries[:60]:
        guid = entry.get("id") or entry.get("link") or entry.get("title", "")
        item_id = _hash(source_id, guid)
        if item_exists(con, item_id):
            continue
        title = (entry.get("title") or "").strip()
        summary = (entry.get("summary") or entry.get("description") or "").strip()
        link = entry.get("link") or ""
        author = entry.get("author") or ""
        published = entry.get("published") or entry.get("updated") or ""
        content_hash = _hash(title.lower())
        insert_raw_item(
            con, item_id=item_id, source_id=source_id, url=link, title=title,
            text=summary, author=author, published_at=published, content_hash=content_hash,
        )
        inserted += 1

    ok = len(parsed.entries) > 0 or not parsed.bozo
    record_source_health(con, source_id=source_id, ok=ok, http_status=200,
                          items_fetched=inserted, error="" if ok else "feed_parse_empty_or_bozo")
    return ok, inserted
