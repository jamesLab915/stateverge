#!/usr/bin/env python3
"""Upload the rendered emotion compilations to their channels (Music category)
and file each into its emotion playlist.

Reads each `*_upload_meta.json` in the compilations dir, uploads the matching
`final_video` with that channel's token, then adds the new video to the playlist
named in the meta (creating it if missing).

Usage:
    upload_emotion_compilations.py [--apply] [--privacy public|unlisted|private]
                                   [--only en_sleep,zh_missing]
Default is a dry run.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path("/Users/ziweizhang/StateVerge")
for p in (str(REPO), str(REPO / "scripts"), str(REPO / "scripts" / "nyc_auto")):
    if p not in sys.path:
        sys.path.insert(0, p)

from update_published_titles import CHANNELS, _service  # noqa: E402
import compilation_assets as CA  # noqa: E402

COMP_DIR = Path("/Volumes/SV_CACHE/renders/emotion_compilations")
RESULT_JSON = COMP_DIR / "upload_results.json"
MUSIC_CATEGORY = "10"


def _find_or_create_playlist(yt, name: str, desc: str) -> str | None:
    if not name:
        return None
    req = yt.playlists().list(part="snippet", mine=True, maxResults=50)
    while req is not None:
        resp = req.execute()
        for it in resp.get("items") or []:
            if it["snippet"]["title"].strip() == name.strip():
                return it["id"]
        req = yt.playlists().list_next(req, resp)
    body = {"snippet": {"title": name, "description": desc or ""}, "status": {"privacyStatus": "public"}}
    return yt.playlists().insert(part="snippet,status", body=body).execute()["id"]


def _upload(yt, meta: dict, video: Path, privacy: str) -> str:
    from googleapiclient.http import MediaFileUpload
    from googleapiclient.errors import HttpError

    desc = CA.merge_description(str(meta.get("description") or ""), str(meta.get("chapters") or ""))
    body = {
        "snippet": {
            "title": str(meta.get("title") or "")[:100],
            "description": desc,
            "tags": list(meta.get("tags") or [])[:60],
            "categoryId": MUSIC_CATEGORY,
        },
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
    }
    media = MediaFileUpload(str(video), chunksize=8 * 1024 * 1024, resumable=True, mimetype="video/mp4")
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media, notifySubscribers=False)
    resp = None
    last = 0.0
    while resp is None:
        try:
            status, resp = req.next_chunk()
            if status:
                pct = int(status.progress() * 100)
                if pct - last >= 10:
                    print(f"      …{pct}%")
                    last = pct
        except HttpError as ex:
            if ex.resp and int(ex.resp.status) in (500, 502, 503, 504):
                time.sleep(5)
                continue
            raise
    return resp["id"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--privacy", default="public", choices=["public", "unlisted", "private"])
    ap.add_argument("--only", default="", help="comma list of <channel>_<emotion> keys to limit")
    args = ap.parse_args()

    only = {x.strip() for x in args.only.split(",") if x.strip()}
    metas = sorted(COMP_DIR.glob("*_upload_meta.json"))
    results: list[dict] = []
    svc_cache: dict[str, object] = {}

    for mp in metas:
        meta = json.loads(mp.read_text(encoding="utf-8"))
        ch = meta.get("channel")
        key = f"{ch}_{meta.get('emotion')}"
        if only and key not in only:
            continue
        video = Path(meta.get("final_video") or "")
        spec = CHANNELS.get(ch)
        ok = bool(spec) and video.is_file()
        print(f"\n##### {key}  ->  {spec['token'].name if spec else '??'}  privacy={args.privacy}")
        print(f"  TITLE: {meta.get('title')}")
        print(f"  VIDEO: {video} ({'ok' if video.is_file() else 'MISSING'})")
        print(f"  PLAYLIST: {meta.get('playlist_name')}")
        if not args.apply or not ok:
            results.append({"key": key, "status": "dry_run" if ok else "skip_missing"})
            continue
        yt = svc_cache.get(ch)
        if yt is None:
            yt = _service(spec["token"])
            svc_cache[ch] = yt
        vid = _upload(yt, meta, video, args.privacy)
        url = f"https://www.youtube.com/watch?v={vid}"
        print(f"  UPLOADED {vid}  {url}")
        thumb = Path(str(meta.get("thumbnail") or ""))
        if thumb.is_file():
            try:
                from googleapiclient.http import MediaFileUpload
                yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb), mimetype="image/jpeg")).execute()
                print("  + custom thumbnail set")
            except Exception as exc:  # noqa: BLE001
                print(f"  WARN thumbnail: {exc}")
        try:
            pid = _find_or_create_playlist(yt, meta.get("playlist_name") or "", meta.get("description") or "")
            if pid:
                yt.playlistItems().insert(
                    part="snippet",
                    body={"snippet": {"playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": vid}}},
                ).execute()
                print(f"  + added to playlist {pid}")
        except Exception as exc:  # noqa: BLE001
            print(f"  WARN playlist: {exc}")
        results.append({"key": key, "video_id": vid, "url": url, "status": "uploaded"})

    if args.apply:
        RESULT_JSON.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nResults → {RESULT_JSON}")
    print(f"\n{'APPLIED' if args.apply else 'DRY RUN'} — {len(results)} compilations")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
