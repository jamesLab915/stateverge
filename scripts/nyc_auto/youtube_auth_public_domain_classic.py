#!/usr/bin/env python3
"""One-time OAuth for **StateVerge Public Domain Classic** → ``token_public_domain_classic.json``.

独立频道，与 James/Fiona 原创（``token_music.json``）分流。

    cd ~/StateVerge
    python3 scripts/nyc_auto/youtube_auth_public_domain_classic.py

在 YouTube 创建新频道后，浏览器 OAuth 时选择该频道。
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
from youtube_token_paths import OFFICIAL_CLIENT_SECRETS_PATH, OFFICIAL_PD_CLASSIC_TOKEN_PATH  # noqa: E402

CONTROL_CENTER_LOGS = Path.home() / "StateVerge_Control_Center" / "logs"
CHANNEL_JSON = CODE_ROOT / "data" / "youtube" / "public_domain_classic_channel.json"
PROFILE_JSON = CODE_ROOT / "config" / "stateverge_public_domain_classic_channel_profile.json"
SERIES_JSON = CODE_ROOT / "config" / "stateverge_public_domain_classic_v1.json"


def _patch_channel_id(ch_id: str, ch_title: str) -> None:
    for path in (CHANNEL_JSON, PROFILE_JSON, SERIES_JSON):
        if not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if "youtube_channel_id" in data:
            data["youtube_channel_id"] = ch_id
        if path == PROFILE_JSON and ch_title:
            data["title"] = ch_title
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    reg = CODE_ROOT / "data" / "youtube" / "channels_registry.json"
    if reg.is_file():
        data = json.loads(reg.read_text(encoding="utf-8"))
        for ch in data.get("channels") or []:
            if ch.get("id") == "stateverge_public_domain_classic":
                ch["youtube_channel_id"] = ch_id
                if ch_title:
                    ch["youtube_channel_title"] = ch_title
        reg.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    note = CODE_ROOT / "data" / "youtube" / "public_domain_classic_channel_id.txt"
    note.write_text(ch_id + "\n", encoding="utf-8")

    pipeline_cfg = Path("/Volumes/SV_CACHE/stateverge_public_domain_classic_channel_auto/config.json")
    if pipeline_cfg.is_file():
        cfg = json.loads(pipeline_cfg.read_text(encoding="utf-8"))
        cfg["youtube_channel_id"] = ch_id
        if ch_title:
            cfg["youtube_channel_title"] = ch_title
        pipeline_cfg.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--client-secrets", type=Path, default=OFFICIAL_CLIENT_SECRETS_PATH)
    ap.add_argument("--token", type=Path, default=OFFICIAL_PD_CLASSIC_TOKEN_PATH)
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

    print("=== StateVerge Public Domain Classic YouTube OAuth ===")
    print(f"token_out={token_out}")
    print("在浏览器中选择 **新创建的 Public Domain Classic 频道**（不要选 StateVerge Music / James-Fiona）。")

    token_out.parent.mkdir(parents=True, exist_ok=True)
    flow = InstalledAppFlow.from_client_secrets_file(str(secrets), MUSIC_SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent")
    token_out.write_text(creds.to_json(), encoding="utf-8")
    print(f"OK: token saved to {token_out}")

    ch_title = ""
    ch_id = ""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        loaded = Credentials.from_authorized_user_file(str(token_out), MUSIC_SCOPES)
        if loaded.expired and loaded.refresh_token:
            loaded.refresh(Request())
        if loaded.valid:
            youtube = build("youtube", "v3", credentials=loaded, cache_discovery=False)
            resp = youtube.channels().list(part="snippet", mine=True).execute()
            items = resp.get("items") or []
            if items:
                ch_id = str(items[0].get("id") or "")
                ch_title = str((items[0].get("snippet") or {}).get("title") or "")
                print(f"OK: channel_title={ch_title}")
                print(f"OK: channel_id={ch_id}")
                _patch_channel_id(ch_id, ch_title)
                print("OK: channel id written to config + registry")
    except Exception as exc:  # noqa: BLE001
        print(f"WARN: post-check failed (token still saved): {exc}")

    CONTROL_CENTER_LOGS.mkdir(parents=True, exist_ok=True)
    report = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "channel_brand": "StateVerge Public Domain Classic",
        "channel_id": ch_id,
        "channel_title": ch_title,
        "token_path": str(token_out),
    }
    (CONTROL_CENTER_LOGS / "youtube_auth_status_pd_classic_v1.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return 0 if ch_id else 4


if __name__ == "__main__":
    raise SystemExit(main())
