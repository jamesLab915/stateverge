#!/usr/bin/env python3
"""List unanswered comments on a channel's videos and draft official boilerplate replies.

Read-only + draft only — never posts. Review the output, then use
post_comment_replies.py with the same --out file to actually send.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_NYC = Path(__file__).resolve().parent
_SCRIPTS = _NYC.parent
for p in (_SCRIPTS, _NYC):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from youtube_scopes import MUSIC_SCOPES

NEEDS_ATTENTION_PATTERNS = re.compile(
    r"[?？]|why|how|when|where|copyright|claim|remove|stolen|"
    r"为什么|怎么|如何|版权|抄|盗|删除|举报",
    re.IGNORECASE,
)

BOILERPLATE = {
    "zh": "谢谢你的收听和留言,很高兴这首歌能陪伴到你 🙏",
    "en": "Thank you so much for listening and taking the time to comment — really glad it resonated with you! 🙏",
}


def guess_lang(text: str) -> str:
    return "zh" if re.search(r"[一-鿿]", text) else "en"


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
    ap.add_argument("--token", type=Path, required=True, help="Path to token_*.json for the channel.")
    ap.add_argument("--max", type=int, default=50, help="Max comment threads to scan.")
    ap.add_argument("--out", type=Path, required=True, help="Where to write the draft review JSON.")
    args = ap.parse_args()

    yt = build_client(args.token)

    ch = yt.channels().list(part="id,snippet", mine=True).execute()
    item = (ch.get("items") or [{}])[0]
    channel_id = item.get("id")
    channel_title = (item.get("snippet") or {}).get("title")

    drafts: list[dict] = []
    skipped_needs_attention: list[dict] = []
    page_token = None
    scanned = 0

    while scanned < args.max:
        resp = yt.commentThreads().list(
            part="snippet",
            allThreadsRelatedToChannelId=channel_id,
            maxResults=min(50, args.max - scanned),
            order="time",
            pageToken=page_token,
        ).execute()
        items = resp.get("items", [])
        if not items:
            break
        for it in items:
            scanned += 1
            top = it["snippet"]["topLevelComment"]["snippet"]
            text = top.get("textOriginal", "")
            reply_count = it["snippet"].get("totalReplyCount", 0)
            if reply_count > 0:
                continue  # already has some reply, skip — needs human judgement either way
            record = {
                "comment_id": it["snippet"]["topLevelComment"]["id"],
                "video_id": it["snippet"].get("videoId"),
                "author": top.get("authorDisplayName"),
                "text": text,
                "published_at": top.get("publishedAt"),
            }
            if NEEDS_ATTENTION_PATTERNS.search(text):
                skipped_needs_attention.append(record)
            else:
                lang = guess_lang(text)
                record["lang"] = lang
                record["draft_reply"] = BOILERPLATE[lang]
                drafts.append(record)
        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    out = {
        "channel_id": channel_id,
        "channel_title": channel_title,
        "scanned": scanned,
        "drafts_ready_to_review": drafts,
        "flagged_needs_human_attention": skipped_needs_attention,
    }
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2))

    print(f"channel: {channel_title} ({channel_id})")
    print(f"scanned {scanned} unanswered threads")
    print(f"  drafted official boilerplate replies: {len(drafts)}")
    print(f"  flagged for human attention (question/complaint/copyright wording): {len(skipped_needs_attention)}")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
