#!/usr/bin/env python3
"""Publish ONE specific, already-approved draft_id to X.

Usage: python3 publish_draft.py <draft_id>

This is the only script in the whole pipeline allowed to call the X post
endpoint. It takes a draft_id on the command line on purpose — there is no
"publish everything pending" mode, so a human always names the exact draft.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from stateverge.cn_news import db, format_post, publish  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: publish_draft.py <draft_id>", file=sys.stderr)
        return 2
    draft_id = sys.argv[1]

    with db.connect() as con:
        row = con.execute("SELECT * FROM drafts WHERE draft_id = ?", (draft_id,)).fetchone()
        if row is None:
            print(f"No such draft: {draft_id}", file=sys.stderr)
            return 2
        if row["status"] != "NEEDS_REVIEW":
            print(f"Refusing: draft status is '{row['status']}', not NEEDS_REVIEW.", file=sys.stderr)
            return 3

        post = format_post.build_post_text(row)
        print(f"Posting {len(post['tweets'])} tweet(s) for draft {draft_id}...")
        tweet_ids = publish.post_thread(post["tweets"])
        publish.record_post(con, draft_id=draft_id, event_id=row["event_id"], tweet_ids=tweet_ids)

    print("OK. Posted:")
    for tid in tweet_ids:
        print(f"  https://x.com/StatevergeCN/status/{tid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
