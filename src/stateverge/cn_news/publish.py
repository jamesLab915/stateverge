"""Actual X posting. Only ever called after a human has approved the exact
text in `format_post.build_post_text()` — this module does not decide
*whether* to post, only *how*.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from requests_oauthlib import OAuth1Session

CREDS_PATH = Path.home() / "StateVerge" / ".secrets" / "x_twitter" / "statevergecn_api.json"


def _session() -> OAuth1Session:
    creds = json.loads(CREDS_PATH.read_text(encoding="utf-8"))
    o1 = creds["oauth1"]
    return OAuth1Session(
        o1["consumer_key"], client_secret=o1["consumer_secret"],
        resource_owner_key=o1["access_token"], resource_owner_secret=o1["access_token_secret"],
    )


def post_thread(tweets: list[str]) -> list[str]:
    """Posts tweets in order, threading each as a reply to the previous. Returns tweet IDs."""
    session = _session()
    tweet_ids: list[str] = []
    prev_id: str | None = None
    for text in tweets:
        body: dict = {"text": text}
        if prev_id is not None:
            body["reply"] = {"in_reply_to_tweet_id": prev_id}
        resp = session.post("https://api.twitter.com/2/tweets", json=body, timeout=15)
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"X post failed ({resp.status_code}): {resp.text[:300]}")
        tweet_id = resp.json()["data"]["id"]
        tweet_ids.append(tweet_id)
        prev_id = tweet_id
    return tweet_ids


def record_post(con: sqlite3.Connection, *, draft_id: str, event_id: str, tweet_ids: list[str]) -> None:
    now = datetime.now(timezone.utc).isoformat()
    for tid in tweet_ids:
        con.execute(
            "INSERT INTO posts (post_id, draft_id, event_id, x_tweet_id, posted_at) VALUES (?, ?, ?, ?, ?)",
            (uuid.uuid4().hex[:16], draft_id, event_id, tid, now),
        )
    con.execute("UPDATE drafts SET status = 'PUBLISHED' WHERE draft_id = ?", (draft_id,))
    con.execute("UPDATE events SET status = 'PUBLISHED', updated_at = ? WHERE event_id = ?", (now, event_id))
