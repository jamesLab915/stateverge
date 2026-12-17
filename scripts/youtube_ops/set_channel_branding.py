#!/usr/bin/env python3
"""Set a channel's banner and watermark from local files.

The profile picture is deliberately absent: the YouTube Data API has never
exposed an endpoint for it, so that one has to be done in Studio by hand.
"""
from __future__ import annotations

import argparse, json, sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--token", type=Path, required=True)
    ap.add_argument("--banner", type=Path)
    ap.add_argument("--watermark", type=Path)
    ap.add_argument("--corner", default="topRight",
                    choices=("topLeft", "topRight", "bottomLeft", "bottomRight"))
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    creds = Credentials.from_authorized_user_info(json.loads(a.token.read_text()))
    if not creds.valid:
        creds.refresh(Request()); a.token.write_text(creds.to_json())
    if a.apply and "https://www.googleapis.com/auth/youtube" not in (creds.scopes or []):
        sys.exit("token lacks the 'youtube' scope")

    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    ch = yt.channels().list(part="snippet,brandingSettings", mine=True).execute()["items"][0]
    cid = ch["id"]
    print(f"[channel] {ch['snippet']['title']}  {cid}")

    if not a.apply:
        print("(dry run; pass --apply)")
        return 0

    if a.banner:
        print(f"[banner] uploading {a.banner.name} ({a.banner.stat().st_size//1024} KB)")
        r = yt.channelBanners().insert(
            media_body=MediaFileUpload(str(a.banner), mimetype="image/png",
                                       resumable=False)).execute()
        url = r["url"]
        bs = ch.get("brandingSettings", {}) or {}
        img = dict(bs.get("image", {}) or {})
        img["bannerExternalUrl"] = url
        # carry the existing channel/branding fields through; a partial
        # brandingSettings update clears anything left out
        body = {"id": cid, "brandingSettings": {**bs, "image": img}}
        yt.channels().update(part="brandingSettings", body=body).execute()
        print(f"[banner] set -> {url[:72]}...")

    if a.watermark:
        print(f"[watermark] uploading {a.watermark.name} "
              f"({a.watermark.stat().st_size//1024} KB)")
        yt.watermarks().set(
            channelId=cid,
            body={"position": {"type": "corner", "cornerPosition": a.corner},
                  "timing": {"type": "offsetFromStart", "offsetMs": "0"},
                  "targetChannelId": cid},
            media_body=MediaFileUpload(str(a.watermark), mimetype="image/png",
                                       resumable=False)).execute()
        print(f"[watermark] set at {a.corner}")

    print("\n[note] profile picture (avatar) has no Data API endpoint - "
          "upload it in YouTube Studio manually.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
