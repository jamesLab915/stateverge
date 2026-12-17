#!/usr/bin/env python3
"""Refresh the NYC channel videos snapshot used by monthly_seo_review.py.

Pulls the authenticated channel's full uploads list (title, publish date,
duration, views/likes/comments, privacy) via the YouTube Data API and writes
it to data/youtube_nyc_analytics/channel_videos_snapshot.json in the same
shape the SEO review script already expects.

Usage:
  python3 scripts/nyc_auto/refresh_channel_snapshot.py
  python3 scripts/nyc_auto/refresh_channel_snapshot.py --token data/youtube/token.json --max 500
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_TOKEN = REPO / "data" / "youtube" / "token.json"
DEFAULT_OUT = REPO / "data" / "youtube_nyc_analytics" / "channel_videos_snapshot.json"

_NYC = Path(__file__).resolve().parent
_SCRIPTS = _NYC.parent
for p in (_SCRIPTS, _NYC):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from youtube_scopes import SCOPES  # noqa: E402


def _chunks(seq: list, n: int):
    for i in range(0, len(seq), n):
        yield seq[i : i + n]


def fetch_snapshot(token_path: Path, max_videos: int) -> dict:
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)

    ch = yt.channels().list(part="contentDetails,snippet", mine=True).execute()
    items = ch.get("items") or []
    if not items:
        raise SystemExit("No channel found for this token")
    channel_id = items[0].get("id")
    uploads = ((items[0].get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
    if not uploads:
        raise SystemExit("Channel has no uploads playlist")

    seen_ids: dict[str, None] = {}
    page_token = None
    raw_count = 0
    raw_ceiling = max_videos * 3  # the uploads playlist can list a video more than once
    while len(seen_ids) < max_videos and raw_count < raw_ceiling:
        resp = (
            yt.playlistItems()
            .list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=page_token)
            .execute()
        )
        for it in resp.get("items") or []:
            vid = (it.get("contentDetails") or {}).get("videoId")
            if vid:
                raw_count += 1
                seen_ids.setdefault(vid, None)
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    video_ids = list(seen_ids)[:max_videos]
    if raw_count > len(video_ids):
        print(f"  note: uploads playlist listed {raw_count} entries for {len(video_ids)} unique videos (deduped)", file=sys.stderr)

    videos: list[dict] = []
    for batch in _chunks(video_ids, 50):
        resp = yt.videos().list(part="snippet,statistics,contentDetails,status", id=",".join(batch)).execute()
        for v in resp.get("items") or []:
            sn = v.get("snippet") or {}
            st = v.get("statistics") or {}
            cd = v.get("contentDetails") or {}
            status = v.get("status") or {}
            published = sn.get("publishedAt") or ""
            videos.append(
                {
                    "id": v.get("id"),
                    "title": sn.get("title") or "",
                    "published": published[:10] if published else "",
                    "duration": cd.get("duration") or "",
                    "views": int(st.get("viewCount") or 0),
                    "likes": int(st.get("likeCount") or 0),
                    "comments": int(st.get("commentCount") or 0),
                    "privacy": status.get("privacyStatus") or "",
                }
            )

    videos.sort(key=lambda v: v.get("published") or "", reverse=True)
    return {
        "channel_id": channel_id,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "videos": videos,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Refresh NYC channel videos snapshot")
    ap.add_argument("--token", type=Path, default=DEFAULT_TOKEN)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--max", type=int, default=2000, help="Max videos to pull (default 2000)")
    args = ap.parse_args()

    if not args.token.is_file():
        print(f"Missing OAuth token: {args.token}", file=sys.stderr)
        print("Run the channel's auth_script first (see data/youtube/channels_registry.json)", file=sys.stderr)
        return 2

    snapshot = fetch_snapshot(args.token.expanduser(), args.max)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Snapshot refreshed → {args.out}")
    print(f"  channel_id: {snapshot['channel_id']}")
    print(f"  videos: {len(snapshot['videos'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
