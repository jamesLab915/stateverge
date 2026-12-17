#!/usr/bin/env python3
"""Show every NEEDS_REVIEW draft formatted exactly as it would post to X.

Read-only — never calls the X API. This is the human-review surface: read
the output, then approve specific draft_ids via publish_draft.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from stateverge.cn_news import db, format_post  # noqa: E402


def main() -> int:
    with db.connect() as con:
        rows = con.execute(
            "SELECT * FROM drafts WHERE status = 'NEEDS_REVIEW' ORDER BY created_at ASC"
        ).fetchall()

        if not rows:
            print("No drafts waiting for review.")
            return 0

        for row in rows:
            post = format_post.build_post_text(row)
            print("=" * 70)
            print(f"draft_id={row['draft_id']}  event_id={row['event_id']}  "
                  f"confidence={row['confidence']}  mode={post['mode']}")
            print("=" * 70)
            for i, tweet in enumerate(post["tweets"], start=1):
                label = f"[{i}/{len(post['tweets'])}]" if post["mode"] == "thread" else "[single tweet]"
                print(f"\n{label} ({len(tweet)} chars)\n{'-'*40}\n{tweet}")
            print()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
