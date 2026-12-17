#!/usr/bin/env python3
"""Upload StateVerge Public Domain Classic channel banner via API.

    python3 scripts/nyc_auto/set_pd_classic_channel_art.py --banner
    python3 scripts/nyc_auto/set_pd_classic_channel_art.py --generate-only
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

from youtube_token_paths import OFFICIAL_PD_CLASSIC_TOKEN_PATH  # noqa: E402
from youtube_scopes import MUSIC_SCOPES  # noqa: E402

PROFILE = _REPO / "config" / "stateverge_public_domain_classic_channel_profile.json"
ART_DIR = _REPO / "assets" / "branding" / "stateverge_public_domain_classic_channel"
BANNER = ART_DIR / "stateverge_pd_classic_banner_2560x1440.png"
AVATAR = ART_DIR / "stateverge_pd_classic_avatar_800x800.png"
LOG = Path.home() / "StateVerge_Control_Center" / "logs" / "pd_classic_channel_art_apply.json"


def _channel_id() -> str:
    return str(json.loads(PROFILE.read_text(encoding="utf-8")).get("youtube_channel_id") or "").strip()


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
    gen = _SCRIPT_DIR / "generate_pd_classic_channel_art.py"
    subprocess.check_call([sys.executable, str(gen)], cwd=str(_REPO))


def upload_banner(token_path: Path) -> dict:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload

    cid = _channel_id()
    _ensure_art()
    youtube = build("youtube", "v3", credentials=_creds(token_path), cache_discovery=False)
    media = MediaFileUpload(str(BANNER), mimetype="image/png", resumable=True)
    ins = youtube.channelBanners().insert(media_body=media).execute()
    url = str(ins.get("url") or "").strip()
    if not url:
        raise RuntimeError(f"channelBanners.insert_no_url:{ins}")

    ch = youtube.channels().list(part="brandingSettings", id=cid).execute()
    items = ch.get("items") or []
    if not items:
        raise RuntimeError("channel_not_found")
    branding = dict(items[0].get("brandingSettings") or {})
    image = dict(branding.get("image") or {})
    image["bannerExternalUrl"] = url
    branding["image"] = image
    youtube.channels().update(
        part="brandingSettings",
        body={"id": cid, "brandingSettings": branding},
    ).execute()
    return {"banner_url": url, "banner_file": str(BANNER)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--token", type=Path, default=OFFICIAL_PD_CLASSIC_TOKEN_PATH)
    ap.add_argument("--generate-only", action="store_true")
    ap.add_argument("--banner", action="store_true")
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

    report: dict = {"channel_id": _channel_id()}
    if args.banner:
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
    report["avatar_note"] = "Upload avatar in YouTube Studio → Customization → Profile"
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Avatar file ready: {AVATAR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
