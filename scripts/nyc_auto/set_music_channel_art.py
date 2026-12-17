#!/usr/bin/env python3
"""Upload StateVerge Music channel banner via API; avatar via Studio helper path.

Banner (API):
    python3 scripts/nyc_auto/set_music_channel_art.py --banner

Generate art only:
    python3 scripts/nyc_auto/set_music_channel_art.py --generate-only
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
_REPO = _SCRIPT_DIR.parents[1]
for p in (_SCRIPT_DIR.parent, _SCRIPT_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from youtube_token_paths import OFFICIAL_MUSIC_TOKEN_PATH  # noqa: E402
from youtube_scopes import MUSIC_SCOPES  # noqa: E402

ART_DIR = _REPO / "assets" / "branding" / "stateverge_music_channel"
BANNER = ART_DIR / "stateverge_music_banner_2560x1440.png"
AVATAR = ART_DIR / "stateverge_music_avatar_800x800.png"
CHANNEL_ID = "UCmnxvL9-ei3jM2Br3wBhuUQ"
LOG = Path.home() / "StateVerge_Control_Center" / "logs" / "music_channel_art_apply.json"


def _creds(token_path: Path):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    c = Credentials.from_authorized_user_file(str(token_path), MUSIC_SCOPES)
    if c.expired and c.refresh_token:
        c.refresh(Request())
    return c


def _ensure_art() -> None:
    if BANNER.is_file() and AVATAR.is_file():
        return
    gen = _SCRIPT_DIR / "generate_music_channel_art.py"
    subprocess.check_call([sys.executable, str(gen)], cwd=str(_REPO))


def upload_banner(token_path: Path) -> dict:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    _ensure_art()
    youtube = build("youtube", "v3", credentials=_creds(token_path), cache_discovery=False)
    media = MediaFileUpload(str(BANNER), mimetype="image/png", resumable=True)
    ins = youtube.channelBanners().insert(media_body=media).execute()
    url = str(ins.get("url") or "").strip()
    if not url:
        raise RuntimeError(f"channelBanners.insert_no_url:{ins}")

    ch = youtube.channels().list(part="brandingSettings", id=CHANNEL_ID).execute()
    items = ch.get("items") or []
    if not items:
        raise RuntimeError("channel_not_found")
    branding = dict(items[0].get("brandingSettings") or {})
    image = dict(branding.get("image") or {})
    image["bannerExternalUrl"] = url
    branding["image"] = image
    youtube.channels().update(
        part="brandingSettings",
        body={"id": CHANNEL_ID, "brandingSettings": branding},
    ).execute()
    return {"banner_url": url, "banner_file": str(BANNER)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--token", type=Path, default=OFFICIAL_MUSIC_TOKEN_PATH)
    ap.add_argument("--generate-only", action="store_true")
    ap.add_argument("--banner", action="store_true", help="Upload banner via YouTube API.")
    args = ap.parse_args()

    if args.generate_only:
        _ensure_art()
        print(f"OK {BANNER}")
        print(f"OK {AVATAR}")
        return 0

    token = args.token.expanduser().resolve()
    if not token.is_file():
        print(f"ERROR: token missing: {token}", file=sys.stderr)
        return 2

    report: dict = {"channel_id": CHANNEL_ID}
    if args.banner or not args.generate_only:
        try:
            report["banner"] = upload_banner(token)
            print("OK: banner uploaded")
        except Exception as exc:  # noqa: BLE001
            report["banner_error"] = repr(exc)
            print(f"ERROR banner: {exc}", file=sys.stderr)
            LOG.parent.mkdir(parents=True, exist_ok=True)
            LOG.write_text(json.dumps(report, indent=2), encoding="utf-8")
            return 1

    report["avatar_file"] = str(AVATAR)
    report["avatar_note"] = (
        "Profile picture must be uploaded in YouTube Studio → Customization → Profile. "
        f"Use file: {AVATAR}"
    )
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Avatar file ready: {AVATAR}")
    print("Upload avatar in Studio if API path unavailable.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
