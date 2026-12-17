#!/usr/bin/env python3
"""Rebrand **StateVerge Music 国语** YouTube channel from channel profile JSON.

Uses ``token_music_zh.json`` + ``MUSIC_SCOPES``.

Dry-run (list only):
    python3 scripts/nyc_auto/rebrand_music_zh_channel.py --dry-run

Apply channel title/description/keywords:
    python3 scripts/nyc_auto/rebrand_music_zh_channel.py --apply
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_REPO = _SCRIPT_DIR.parent.parent
for p in (_SCRIPT_DIR.parent, _SCRIPT_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from stateverge_paths import CODE_ROOT  # noqa: E402
from youtube_scopes import MUSIC_SCOPES  # noqa: E402
from youtube_token_paths import OFFICIAL_MUSIC_ZH_TOKEN_PATH  # noqa: E402

PROFILE_PATH = CODE_ROOT / "config" / "stateverge_music_zh_channel_profile.json"
LOG_DIR = Path.home() / "StateVerge_Control_Center" / "logs"


def _load_profile() -> dict:
    return json.loads(PROFILE_PATH.read_text(encoding="utf-8"))


def _creds(token_path: Path):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    creds = Credentials.from_authorized_user_file(str(token_path), MUSIC_SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return creds


def _youtube(token_path: Path):
    from googleapiclient.discovery import build

    return build("youtube", "v3", credentials=_creds(token_path), cache_discovery=False)


def _get_channel(youtube, channel_id: str) -> dict:
    resp = youtube.channels().list(part="snippet,contentDetails,brandingSettings", id=channel_id).execute()
    items = resp.get("items") or []
    if not items:
        resp = youtube.channels().list(part="snippet,contentDetails,brandingSettings", mine=True).execute()
        items = resp.get("items") or []
    if not items:
        raise RuntimeError("channel_not_found")
    return items[0]


def _list_all_video_ids(youtube, uploads_playlist_id: str) -> list[str]:
    ids: list[str] = []
    token = None
    while True:
        req = youtube.playlistItems().list(
            part="contentDetails",
            playlistId=uploads_playlist_id,
            maxResults=50,
            pageToken=token,
        )
        resp = req.execute()
        for it in resp.get("items") or []:
            vid = str((it.get("contentDetails") or {}).get("videoId") or "").strip()
            if vid:
                ids.append(vid)
        token = resp.get("nextPageToken")
        if not token:
            break
    return ids


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--token", type=Path, default=OFFICIAL_MUSIC_ZH_TOKEN_PATH)
    ap.add_argument("--dry-run", action="store_true", help="List channel + videos only; no writes.")
    ap.add_argument("--apply", action="store_true", help="Update channel title/description/keywords.")
    ap.add_argument("--delete-all-videos", action="store_true", help="Delete every video in uploads playlist.")
    ap.add_argument("--yes-delete-all", action="store_true", help="Required confirmation for --delete-all-videos.")
    args = ap.parse_args()

    token_path = args.token.expanduser().resolve()
    if not token_path.is_file():
        print(f"ERROR: token missing: {token_path}", file=sys.stderr)
        print("Run: python3 scripts/nyc_auto/youtube_auth_music_zh.py", file=sys.stderr)
        return 2

    profile = _load_profile()
    channel_id = str(profile.get("youtube_channel_id") or "").strip()

    try:
        youtube = _youtube(token_path)
        ch = _get_channel(youtube, channel_id)
    except Exception as exc:  # noqa: BLE001
        low = str(exc).lower()
        if "insufficient" in low or "403" in low:
            print("ERROR: token needs re-auth with MUSIC_SCOPES.", file=sys.stderr)
            print("Run: python3 scripts/nyc_auto/youtube_auth_music_zh.py", file=sys.stderr)
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 3

    cid = str(ch.get("id") or "")
    sn = ch.get("snippet") or {}
    uploads = ((ch.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads") or ""
    old_title = str(sn.get("title") or "")

    print("=== rebrand_music_zh_channel ===")
    print(f"channel_id={cid}")
    print(f"current_title={old_title}")
    print(f"target_title={profile.get('title')}")
    print(f"uploads_playlist={uploads}")

    video_ids: list[str] = []
    if uploads:
        video_ids = _list_all_video_ids(youtube, uploads)
    print(f"video_count={len(video_ids)}")

    report = {
        "channel_id": cid,
        "old_title": old_title,
        "new_title": profile.get("title"),
        "video_ids": video_ids,
        "dry_run": bool(args.dry_run),
        "apply": bool(args.apply),
        "delete_all": bool(args.delete_all_videos),
    }

    if args.dry_run or (not args.apply and not args.delete_all_videos):
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        (LOG_DIR / "music_zh_channel_rebrand_dry_run.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print("OK: dry-run report written.")
        return 0

    if args.apply:
        branding = dict(ch.get("brandingSettings") or {})
        ch_block = dict(branding.get("channel") or {})
        # YouTube API forbids changing channel title (channelTitleUpdateForbidden).
        ch_block.update(
            {
                "description": profile["description"],
                "keywords": profile.get("keywords", ""),
                "defaultLanguage": profile.get("default_language", "zh-CN"),
                "country": profile.get("country", "US"),
            }
        )
        branding["channel"] = ch_block
        youtube.channels().update(
            part="brandingSettings",
            body={"id": cid, "brandingSettings": branding},
        ).execute()
        print("OK: channel description/keywords updated")
        if old_title != profile.get("title"):
            print(f"NOTE: channel title still '{old_title}' — rename in Studio (API cannot change title).")
            print(
                f"Studio: https://studio.youtube.com/channel/{cid}/editing/details"
            )
            print(f"Target title: {profile.get('title')}")

    deleted: list[str] = []
    failed: list[dict] = []
    if args.delete_all_videos:
        if not args.yes_delete_all:
            print("ERROR: pass --yes-delete-all to confirm video deletion.", file=sys.stderr)
            return 4
        for vid in video_ids:
            try:
                youtube.videos().delete(id=vid).execute()
                deleted.append(vid)
                print(f"DELETED: {vid}")
                time.sleep(0.35)
            except Exception as exc:  # noqa: BLE001
                failed.append({"video_id": vid, "error": repr(exc)})
                print(f"WARN: delete failed {vid}: {exc}")

    report["deleted_video_ids"] = deleted
    report["delete_failed"] = failed
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    out = LOG_DIR / "music_zh_channel_rebrand_apply.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"OK: report {out}")
    return 0 if not failed else 5


if __name__ == "__main__":
    raise SystemExit(main())
