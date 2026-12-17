#!/usr/bin/env python3
"""Publish ONE specific, already-approved quote_card to X. Usage: publish_quote_card.py <card_id>"""
from __future__ import annotations

import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from stateverge.cn_news import db, format_post, publish  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: publish_quote_card.py <card_id>", file=sys.stderr)
        return 2
    card_id = sys.argv[1]

    with db.connect() as con:
        row = con.execute("SELECT * FROM quote_cards WHERE card_id = ?", (card_id,)).fetchone()
        if row is None:
            print(f"No such card: {card_id}", file=sys.stderr)
            return 2
        if row["status"] != "NEEDS_REVIEW":
            print(f"Refusing: card status is '{row['status']}', not NEEDS_REVIEW.", file=sys.stderr)
            return 3
        if not row["quote_verified"]:
            print("Refusing: quote_verified is false for this card.", file=sys.stderr)
            return 3

        post = format_post.build_quote_post_text(row)
        print(f"Posting {len(post['tweets'])} tweet(s) for card {card_id}...")
        tweet_ids = publish.post_thread(post["tweets"])

        now = datetime.now(timezone.utc).isoformat()
        try:
            con.execute("ALTER TABLE quote_cards ADD COLUMN x_tweet_ids TEXT")
        except Exception:  # noqa: BLE001 — column already exists
            pass
        try:
            con.execute("ALTER TABLE quote_cards ADD COLUMN posted_at TEXT")
        except Exception:  # noqa: BLE001
            pass
        con.execute(
            "UPDATE quote_cards SET status = 'PUBLISHED', x_tweet_ids = ?, posted_at = ? WHERE card_id = ?",
            (",".join(tweet_ids), now, card_id),
        )

    print("OK. Posted:")
    for tid in tweet_ids:
        print(f"  https://x.com/StatevergeCN/status/{tid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
