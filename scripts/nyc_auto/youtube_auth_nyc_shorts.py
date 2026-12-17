#!/usr/bin/env python3
"""OAuth for **StateVerge Light** YouTube channel → ``data/youtube/token_shorts.json``.

Formerly Real NYC Shorts. Separate from:
- ``token.json`` — StateVerge NYC long-form
- ``token_music.json`` — StateVerge Music (healing MV production line)

    cd ~/StateVerge
    python3 scripts/nyc_auto/youtube_auth_nyc_shorts.py
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

_NYC_AUTO = Path(__file__).resolve().parent
if str(_NYC_AUTO) not in sys.path:
    sys.path.insert(0, str(_NYC_AUTO))

from stateverge_paths import CODE_ROOT  # noqa: E402
from youtube_scopes import MUSIC_SCOPES  # noqa: E402
from youtube_token_paths import OFFICIAL_CLIENT_SECRETS_PATH, OFFICIAL_NYC_SHORTS_TOKEN_PATH  # noqa: E402

CONTROL_CENTER_LOGS = Path.home() / "StateVerge_Control_Center" / "logs"
PROFILE_PATH = CODE_ROOT / "config" / "stateverge_light_youtube_channel_profile.json"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--client-secrets", type=Path, default=OFFICIAL_CLIENT_SECRETS_PATH)
    ap.add_argument("--token", type=Path, default=OFFICIAL_NYC_SHORTS_TOKEN_PATH)
    args = ap.parse_args()

    secrets = args.client_secrets.expanduser().resolve()
    token_out = args.token.expanduser().resolve()
    if not secrets.is_file():
        print(f"ERROR: client secrets not found: {secrets}", file=sys.stderr)
        return 2

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("ERROR: pip install -r requirements-youtube.txt", file=sys.stderr)
        return 1

    flow = InstalledAppFlow.from_client_secrets_file(str(secrets), MUSIC_SCOPES)
    creds = flow.run_local_server(port=0, open_browser=True)
    token_out.parent.mkdir(parents=True, exist_ok=True)
    token_out.write_text(creds.to_json(), encoding="utf-8")

    title = ""
    cid = ""
    try:
        from googleapiclient.discovery import build

        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        resp = yt.channels().list(part="snippet", mine=True).execute()
        items = resp.get("items") or []
        if items:
            title = str((items[0].get("snippet") or {}).get("title") or "")
            cid = str(items[0].get("id") or "")
    except Exception as exc:  # noqa: BLE001
        print(f"WARN: could not read channel: {exc}", file=sys.stderr)

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "timestamp": ts,
        "status": "success",
        "channel_brand": "StateVerge Light",
        "token_path": str(token_out),
        "channel_title": title,
        "channel_id": cid,
        "profile_path": str(PROFILE_PATH),
    }
    CONTROL_CENTER_LOGS.mkdir(parents=True, exist_ok=True)
    (CONTROL_CENTER_LOGS / "youtube_auth_status_nyc_shorts_v1.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"token written: {token_out}")
    print(f"channel: {title!r} id={cid!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
