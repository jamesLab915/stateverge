#!/usr/bin/env python3
"""OAuth for **张子维 Ziwei Zhang** MV uploads → ``data/youtube/token_shorts.json``.

Repurposes the former Real NYC Shorts OAuth slot. Re-run after scope changes.

    cd ~/StateVerge
    python3 scripts/nyc_auto/youtube_auth_zhang_ziwei.py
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
from youtube_token_paths import (  # noqa: E402
    OFFICIAL_CLIENT_SECRETS_PATH,
    OFFICIAL_ZHANG_ZIWEI_TOKEN_PATH,
)

CONTROL_CENTER_LOGS = Path.home() / "StateVerge_Control_Center" / "logs"
PROFILE_PATH = CODE_ROOT / "config" / "stateverge_zhang_ziwei_channel_profile.json"


def _expected_channel_id() -> str:
    try:
        prof = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
        return str(prof.get("youtube_channel_id") or "").strip()
    except (OSError, json.JSONDecodeError):
        return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--client-secrets", type=Path, default=OFFICIAL_CLIENT_SECRETS_PATH)
    ap.add_argument("--token", type=Path, default=OFFICIAL_ZHANG_ZIWEI_TOKEN_PATH)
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
        return 2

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

    exp = _expected_channel_id()
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "timestamp": ts,
        "status": "success",
        "channel_brand": "国语音乐",
        "featured_artist": "张子维 Ziwei Zhang",
        "expected_channel_id": exp,
        "token_path": str(token_out),
        "channel_title": title,
        "channel_id": cid,
        "repurposed_from": "Real NYC Shorts",
    }
    CONTROL_CENTER_LOGS.mkdir(parents=True, exist_ok=True)
    (CONTROL_CENTER_LOGS / "youtube_auth_status_zhang_ziwei_v1.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"token written: {token_out}")
    print(f"channel: {title!r} id={cid!r} expected={exp!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
