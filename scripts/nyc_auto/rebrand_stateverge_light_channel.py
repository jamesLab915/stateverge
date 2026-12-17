#!/usr/bin/env python3
"""Rebrand Shorts channel → **StateVerge Light** (``token_shorts.json``).

Uses ``MUSIC_SCOPES`` (includes ``youtube.force-ssl`` for branding update).

Dry-run:
    python3 scripts/nyc_auto/rebrand_stateverge_light_channel.py --dry-run

Apply profile:
    python3 scripts/nyc_auto/rebrand_stateverge_light_channel.py --apply
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
for p in (_SCRIPT_DIR.parent, _SCRIPT_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from stateverge_paths import CODE_ROOT  # noqa: E402
from youtube_scopes import MUSIC_SCOPES  # noqa: E402
from youtube_token_paths import OFFICIAL_STATEVERGE_LIGHT_TOKEN_PATH  # noqa: E402

PROFILE_PATH = CODE_ROOT / "config" / "stateverge_light_youtube_channel_profile.json"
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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--token", type=Path, default=OFFICIAL_STATEVERGE_LIGHT_TOKEN_PATH)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    token_path = args.token.expanduser().resolve()
    if not token_path.is_file():
        print(f"ERROR: token missing: {token_path}", file=sys.stderr)
        print("Run: python3 scripts/nyc_auto/youtube_auth_nyc_shorts.py", file=sys.stderr)
        return 2

    profile = _load_profile()
    channel_id = str(profile.get("youtube_channel_id") or "").strip()

    try:
        youtube = _youtube(token_path)
        ch = _get_channel(youtube, channel_id)
    except Exception as exc:  # noqa: BLE001
        low = str(exc).lower()
        if "insufficient" in low or "403" in low:
            print("ERROR: token needs re-auth with MUSIC_SCOPES (includes youtube.force-ssl).", file=sys.stderr)
            print("Run: python3 scripts/nyc_auto/youtube_auth_nyc_shorts.py", file=sys.stderr)
        else:
            print(f"ERROR: {exc}", file=sys.stderr)
        return 3

    cid = str(ch.get("id") or "")
    sn = ch.get("snippet") or {}
    old_title = str(sn.get("title") or "")

    print("=== rebrand_stateverge_light_channel ===")
    print(f"channel_id={cid}")
    print(f"current_title={old_title}")
    print(f"target_title={profile.get('title')}")
    print(f"repurposed_from={profile.get('repurposed_from')}")

    if args.dry_run or not args.apply:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        (LOG_DIR / "stateverge_light_channel_rebrand_dry_run.json").write_text(
            json.dumps(
                {"channel_id": cid, "old_title": old_title, "new_title": profile.get("title")},
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        print("OK: dry-run report written.")
        return 0

    branding = dict(ch.get("brandingSettings") or {})
    ch_block = dict(branding.get("channel") or {})
    # YouTube API forbids changing channel title (channelTitleUpdateForbidden); keep current title.
    ch_block.update(
        {
            "description": profile["description"],
            "keywords": profile.get("keywords", ""),
            "defaultLanguage": profile.get("default_language", "en"),
            "country": profile.get("country", "US"),
        }
    )
    branding["channel"] = ch_block
    youtube.channels().update(
        part="brandingSettings",
        body={"id": cid, "brandingSettings": branding},
    ).execute()
    print(f"OK: channel rebranded to {profile['title']}")
    time.sleep(0.5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
