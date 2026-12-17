#!/usr/bin/env python3
"""Create/curate emotion playlists on YouTube and file published videos into them.

Playlists are a strong discovery/algorithm signal (topical clustering + session
time). We only create a playlist for an emotion bucket that actually has at least
one published video, then add the matching videos (idempotent).

Usage:
    build_emotion_playlists.py [--apply] [--channel en,zh,pd]
Default is a dry run.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path("/Users/ziweizhang/StateVerge")
for p in (str(REPO), str(REPO / "scripts"), str(REPO / "scripts" / "nyc_auto")):
    if p not in sys.path:
        sys.path.insert(0, p)

import re  # noqa: E402

from update_published_titles import (  # noqa: E402
    CHANNELS,
    _bucket_for,
    _clean_song,
    _en_classify,
    _enumerate_uploads,
    _load,
    _service,
)


def _list_my_playlists(yt) -> dict[str, str]:
    out: dict[str, str] = {}
    req = yt.playlists().list(part="snippet", mine=True, maxResults=50)
    while req is not None:
        resp = req.execute()
        for it in resp.get("items") or []:
            out[it["snippet"]["title"].strip()] = it["id"]
        req = yt.playlists().list_next(req, resp)
    return out


def _playlist_video_ids(yt, playlist_id: str) -> set[str]:
    from googleapiclient.errors import HttpError
    ids: set[str] = set()
    req = yt.playlistItems().list(part="contentDetails", playlistId=playlist_id, maxResults=50)
    while req is not None:
        try:
            resp = req.execute()
        except HttpError as ex:
            if getattr(ex, "status_code", None) == 404 or "playlistNotFound" in str(ex):
                return ids
            raise
        for it in resp.get("items") or []:
            vid = (it.get("contentDetails") or {}).get("videoId")
            if vid:
                ids.add(vid)
        req = yt.playlistItems().list_next(req, resp)
    return ids


def run_channel(ch: str, spec: dict, apply: bool, source: str = "ledger") -> None:
    tax = _load(spec["taxonomy"])
    emos = tax.get("emotions") or {}
    by_bucket: dict[str, list[str]] = {}

    seen: set[str] = set()

    def add(vid: str, bucket: str | None) -> None:
        if vid and bucket and vid not in seen:
            seen.add(vid)
            by_bucket.setdefault(bucket, []).append(vid)

    # ledger rows always carry a reliable song name -> bucket
    for r in (_load(spec["ledger"]).get("entries") or {}).values():
        display = str(r.get("public_title") or r.get("song_title") or "").strip()
        add(r.get("youtube_video_id"),
            _bucket_for(spec["kind"], tax, display, str(r.get("album_folder") or "")))

    # uploads source additionally classifies songs still showing the old `"Song" ·` title
    if source == "uploads":
        yt0 = _service(spec["token"])
        for vid, title in _enumerate_uploads(yt0):
            m = re.search(r'"([^"]+)"', title)  # song is quoted (start in old titles, end in new)
            if m:
                add(vid, _en_classify(tax, _clean_song(m.group(1)), title))

    print(f"\n##### {ch.upper()} — {len(by_bucket)} playlists with published videos")
    for bk, vids in by_bucket.items():
        e = emos.get(bk) or {}
        print(f"  [{bk}] {e.get('playlist_name')}  ← {len(vids)} videos")

    if not apply or not by_bucket:
        return

    yt = _service(spec["token"])
    existing = _list_my_playlists(yt)
    for bk, vids in by_bucket.items():
        e = emos.get(bk) or {}
        name = str(e.get("playlist_name") or bk).strip()
        pid = existing.get(name)
        just_created = False
        if not pid:
            body = {
                "snippet": {"title": name, "description": str(e.get("playlist_desc") or "")},
                "status": {"privacyStatus": "public"},
            }
            pid = yt.playlists().insert(part="snippet,status", body=body).execute()["id"]
            existing[name] = pid
            just_created = True
            print(f"  CREATED playlist '{name}' ({pid})")
        # a freshly-created playlist is empty (and not yet queryable due to eventual consistency)
        already = set() if just_created else _playlist_video_ids(yt, pid)
        for vid in vids:
            if vid in already:
                continue
            yt.playlistItems().insert(
                part="snippet",
                body={"snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": vid}}},
            ).execute()
            print(f"    + {vid} -> {name}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--channel", default="en,zh,pd")
    ap.add_argument("--source", default="ledger", choices=["ledger", "uploads"])
    args = ap.parse_args()
    for ch in [c.strip() for c in args.channel.split(",") if c.strip()]:
        if ch in CHANNELS:
            run_channel(ch, CHANNELS[ch], args.apply, args.source)
    print(f"\n{'APPLIED' if args.apply else 'DRY RUN'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
