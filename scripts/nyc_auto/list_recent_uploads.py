#!/usr/bin/env python3
"""List recent uploads on the authenticated channel with processing/privacy status."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_NYC = Path(__file__).resolve().parent
_SCRIPTS = _NYC.parent
for p in (_SCRIPTS, _NYC):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from youtube_scopes import SCOPES


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--token", type=Path, default=Path("data/youtube/token.json"))
    ap.add_argument("--max", type=int, default=10)
    args = ap.parse_args()

    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file(str(args.token), SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)

    ch = yt.channels().list(part="contentDetails,snippet", mine=True).execute()
    item = (ch.get("items") or [{}])[0]
    title = (item.get("snippet") or {}).get("title")
    uploads = (((item.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads"))
    print(f"CHANNEL: {title}")
    if not uploads:
        print("no uploads playlist")
        return 0
    pl = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=args.max).execute()
    vids = [it["contentDetails"]["videoId"] for it in pl.get("items", [])]
    if not vids:
        print("no videos")
        return 0
    vresp = yt.videos().list(
        part="snippet,status,processingDetails,contentDetails",
        id=",".join(vids),
    ).execute()
    for v in vresp.get("items", []):
        sn = v.get("snippet") or {}
        st = v.get("status") or {}
        pd = v.get("processingDetails") or {}
        cd = v.get("contentDetails") or {}
        print("-" * 70)
        print(f"title    : {sn.get('title')}")
        print(f"videoId  : {v.get('id')}  https://youtu.be/{v.get('id')}")
        print(f"published: {sn.get('publishedAt')}  duration={cd.get('duration')}")
        print(f"privacy  : {st.get('privacyStatus')}  uploadStatus={st.get('uploadStatus')}")
        print(f"processing: {pd.get('processingStatus')}  "
              f"parts={pd.get('processingProgress')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
