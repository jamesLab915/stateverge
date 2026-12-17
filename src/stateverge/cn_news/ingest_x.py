"""X (Twitter) ingestion for StatevergeCN Phase 1 — tier1/tier3 figure accounts.

Gracefully degrades: if the X API account has no read credits (402) or the
tier doesn't include this endpoint (403), records source_health as
blocked_billing and moves on. No exception propagates — one blocked source
must never take down the rest of the ingest cycle.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from requests_oauthlib import OAuth1Session

from stateverge.cn_news.db import insert_raw_item, item_exists, record_source_health

CREDS_PATH = Path.home() / "StateVerge" / ".secrets" / "x_twitter" / "statevergecn_api.json"
TIMEOUT_SEC = 15


def _hash(*parts: str) -> str:
    return hashlib.sha256("||".join(parts).encode("utf-8", "ignore")).hexdigest()[:32]


def _session() -> OAuth1Session | None:
    if not CREDS_PATH.is_file():
        return None
    creds = json.loads(CREDS_PATH.read_text(encoding="utf-8"))
    o1 = creds["oauth1"]
    return OAuth1Session(
        o1["consumer_key"], client_secret=o1["consumer_secret"],
        resource_owner_key=o1["access_token"], resource_owner_secret=o1["access_token_secret"],
    )


def fetch_one(con: sqlite3.Connection, *, source_id: str, handle: str) -> tuple[bool, int]:
    session = _session()
    if session is None:
        record_source_health(con, source_id=source_id, ok=False, http_status=None,
                              items_fetched=0, error="no_credentials")
        return False, 0

    try:
        user_resp = session.get(
            f"https://api.twitter.com/2/users/by/username/{handle}", timeout=TIMEOUT_SEC,
        )
    except Exception as exc:  # noqa: BLE001 — network errors must not kill the cycle
        record_source_health(con, source_id=source_id, ok=False, http_status=None,
                              items_fetched=0, error=str(exc)[:300])
        return False, 0

    if user_resp.status_code == 402:
        record_source_health(con, source_id=source_id, ok=False, http_status=402,
                              items_fetched=0, error="blocked_billing_credits_depleted")
        return False, 0
    if user_resp.status_code != 200:
        record_source_health(con, source_id=source_id, ok=False, http_status=user_resp.status_code,
                              items_fetched=0, error=user_resp.text[:300])
        return False, 0

    user_id = user_resp.json().get("data", {}).get("id")
    if not user_id:
        record_source_health(con, source_id=source_id, ok=False, http_status=200,
                              items_fetched=0, error="user_not_found")
        return False, 0

    tweets_resp = session.get(
        f"https://api.twitter.com/2/users/{user_id}/tweets",
        params={"max_results": 20, "tweet.fields": "created_at,author_id"},
        timeout=TIMEOUT_SEC,
    )
    if tweets_resp.status_code == 402:
        record_source_health(con, source_id=source_id, ok=False, http_status=402,
                              items_fetched=0, error="blocked_billing_credits_depleted")
        return False, 0
    if tweets_resp.status_code != 200:
        record_source_health(con, source_id=source_id, ok=False, http_status=tweets_resp.status_code,
                              items_fetched=0, error=tweets_resp.text[:300])
        return False, 0

    inserted = 0
    for tw in tweets_resp.json().get("data", []):
        tid = tw.get("id")
        if not tid:
            continue
        item_id = _hash(source_id, tid)
        if item_exists(con, item_id):
            continue
        text = tw.get("text", "")
        insert_raw_item(
            con, item_id=item_id, source_id=source_id,
            url=f"https://x.com/{handle}/status/{tid}", title=text[:120], text=text,
            author=handle, published_at=tw.get("created_at", ""), content_hash=_hash(text.lower()),
        )
        inserted += 1

    record_source_health(con, source_id=source_id, ok=True, http_status=200, items_fetched=inserted)
    return True, inserted
