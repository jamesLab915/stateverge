#!/usr/bin/env python3
"""Post the drafted replies from draft_comment_replies.py's --out review file.

Requires --confirm to actually post; otherwise just prints what would be sent.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

_NYC = Path(__file__).resolve().parent
_SCRIPTS = _NYC.parent
for p in (_SCRIPTS, _NYC):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from youtube_scopes import MUSIC_SCOPES


def build_client(token_path: Path):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file(str(token_path), MUSIC_SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--token", type=Path, required=True)
    ap.add_argument("--review", type=Path, required=True, help="Output of draft_comment_replies.py --out.")
    ap.add_argument("--confirm", action="store_true", help="Actually post. Without this, dry-run only.")
    args = ap.parse_args()

    review = json.loads(args.review.read_text())
    drafts = review.get("drafts_ready_to_review", [])
    print(f"{len(drafts)} drafted replies for channel {review.get('channel_title')}")

    if not args.confirm:
        for d in drafts:
            print(f"  [DRY-RUN] would reply to {d['author']!r} on video {d['video_id']}: {d['draft_reply']!r}")
        print("Dry-run only — pass --confirm to actually post.")
        return 0

    yt = build_client(args.token)
    ok, failed = 0, 0
    for d in drafts:
        try:
            yt.comments().insert(
                part="snippet",
                body={"snippet": {"parentId": d["comment_id"], "textOriginal": d["draft_reply"]}},
            ).execute()
            ok += 1
            print(f"  ✅ replied to {d['author']!r} on {d['video_id']}")
        except Exception as exc:
            failed += 1
            print(f"  ❌ failed for {d['author']!r} on {d['video_id']}: {exc}")
        time.sleep(1)
    print(f"done: {ok} posted, {failed} failed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
