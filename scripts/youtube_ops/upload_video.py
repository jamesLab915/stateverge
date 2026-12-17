#!/usr/bin/env python3
"""Resumable single-video upload. Built for large 4K masters (tens of GB)."""
from __future__ import annotations

import argparse, json, sys, time
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

ROOT = Path(__file__).resolve().parents[2]
CHUNK = 64 * 1024 * 1024          # 64 MB per request: fewer round trips, still resumable
RETRY_STATUS = {500, 502, 503, 504}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("file", type=Path)
    ap.add_argument("--token", type=Path, default=ROOT / "data/youtube/token.json")
    ap.add_argument("--title", required=True)
    ap.add_argument("--description", default="")
    ap.add_argument("--tags", default="")
    ap.add_argument("--category", default="19")       # 19 = Travel & Events
    ap.add_argument("--privacy", default="private",
                    choices=("private", "unlisted", "public"))
    ap.add_argument("--made-for-kids", action="store_true")
    a = ap.parse_args()

    if not a.file.is_file():
        sys.exit(f"not found: {a.file}")
    size = a.file.stat().st_size

    creds = Credentials.from_authorized_user_info(json.loads(a.token.read_text()))
    if not creds.valid:
        creds.refresh(Request()); a.token.write_text(creds.to_json())
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)

    ch = yt.channels().list(part="snippet", mine=True).execute()["items"][0]
    print(f"[channel]  {ch['snippet']['title']}  ({ch['id']})")
    print(f"[file]     {a.file.name}  {size/2**30:.2f} GiB")
    print(f"[title]    {a.title}")
    print(f"[privacy]  {a.privacy}\n")

    body = {
        "snippet": {
            "title": a.title,
            "description": a.description,
            "tags": [t.strip() for t in a.tags.split(",") if t.strip()],
            "categoryId": a.category,
        },
        "status": {
            "privacyStatus": a.privacy,
            "selfDeclaredMadeForKids": bool(a.made_for_kids),
            "embeddable": True,
        },
    }
    media = MediaFileUpload(str(a.file), chunksize=CHUNK, resumable=True,
                            mimetype="video/mp4")
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)

    resp, err, tries, t0, last = None, 0, 0, time.time(), 0.0
    while resp is None:
        try:
            status, resp = req.next_chunk()
            tries = 0
            if status:
                pct = status.progress() * 100
                if pct - last >= 2 or pct >= 99:
                    el = time.time() - t0
                    done = size * status.progress()
                    rate = done / el / 2**20 if el else 0
                    eta = (size - done) / (done / el) / 60 if done else 0
                    print(f"  {pct:5.1f}%  {done/2**30:6.2f}/{size/2**30:.2f} GiB  "
                          f"{rate:6.1f} MiB/s  剩约 {eta:5.1f} 分", flush=True)
                    last = pct
        except HttpError as e:
            if e.resp.status in RETRY_STATUS and tries < 8:
                tries += 1
                w = min(2 ** tries, 60)
                print(f"  transient {e.resp.status}; retry {tries} in {w}s", flush=True)
                time.sleep(w); continue
            raise
        except (ConnectionError, TimeoutError, OSError) as e:
            if tries < 8:
                tries += 1
                w = min(2 ** tries, 60)
                print(f"  network error ({e}); retry {tries} in {w}s", flush=True)
                time.sleep(w); continue
            raise

    vid = resp["id"]
    print(f"\n[done] https://youtu.be/{vid}")
    print(f"[done] studio: https://studio.youtube.com/video/{vid}/edit")
    print(f"[done] elapsed {(time.time()-t0)/60:.1f} min")
    print("[note] 4K processing continues after upload; until it finishes "
          "viewers are served a lower resolution.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
