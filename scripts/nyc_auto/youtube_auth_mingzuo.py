#!/usr/bin/env python3
"""一次性 OAuth 授权《名作背后》频道 → ``token_mingzuo.json``。

独立频道，与 Music / Public Domain Classic 等分流。

    cd ~/StateVerge
    .venv/bin/python scripts/nyc_auto/youtube_auth_mingzuo.py

先在 YouTube 创建新频道「名作背后」，浏览器 OAuth 时务必选择该新频道
（不要选 StateVerge Music / Public Domain Classic 等已有频道）。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_NYC_AUTO = Path(__file__).resolve().parent
if str(_NYC_AUTO) not in sys.path:
    sys.path.insert(0, str(_NYC_AUTO))

from youtube_scopes import MUSIC_SCOPES  # noqa: E402
from youtube_token_paths import (  # noqa: E402
    OFFICIAL_CLIENT_SECRETS_PATH,
    OFFICIAL_MINGZUO_TOKEN_PATH,
)

CODE_ROOT = Path(__file__).resolve().parents[2]
CONTROL_CENTER_LOGS = Path.home() / "StateVerge_Control_Center" / "logs"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--client-secrets", type=Path, default=OFFICIAL_CLIENT_SECRETS_PATH)
    ap.add_argument("--token", type=Path, default=OFFICIAL_MINGZUO_TOKEN_PATH)
    args = ap.parse_args()

    secrets = args.client_secrets.expanduser().resolve()
    token_out = args.token.expanduser().resolve()
    if not secrets.is_file():
        print(f"ERROR: client secrets not found: {secrets}", file=sys.stderr)
        return 2

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("ERROR: 用仓库 .venv 运行：.venv/bin/python scripts/nyc_auto/youtube_auth_mingzuo.py", file=sys.stderr)
        return 1

    print("=== 名作背后 (Behind the Masterpiece) YouTube OAuth ===")
    print(f"token_out={token_out}")
    print("在浏览器中选择 **新创建的「名作背后」频道**（不要选 Music / Public Domain Classic）。")

    token_out.parent.mkdir(parents=True, exist_ok=True)
    flow = InstalledAppFlow.from_client_secrets_file(str(secrets), MUSIC_SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent")
    token_out.write_text(creds.to_json(), encoding="utf-8")
    print(f"OK: token saved to {token_out}")

    ch_id = ch_title = ""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        loaded = Credentials.from_authorized_user_file(str(token_out), MUSIC_SCOPES)
        if loaded.expired and loaded.refresh_token:
            loaded.refresh(Request())
        if loaded.valid:
            youtube = build("youtube", "v3", credentials=loaded, cache_discovery=False)
            items = youtube.channels().list(part="snippet", mine=True).execute().get("items") or []
            if items:
                ch_id = str(items[0].get("id") or "")
                ch_title = str((items[0].get("snippet") or {}).get("title") or "")
                print(f"OK: channel_title={ch_title}")
                print(f"OK: channel_id={ch_id}")
                note = CODE_ROOT / "data" / "youtube" / "mingzuo_channel_id.txt"
                note.write_text(ch_id + "\n", encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"WARN: post-check failed (token still saved): {exc}")

    CONTROL_CENTER_LOGS.mkdir(parents=True, exist_ok=True)
    (CONTROL_CENTER_LOGS / "youtube_auth_status_mingzuo_v1.json").write_text(
        json.dumps({
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "channel_brand": "名作背后",
            "channel_id": ch_id,
            "channel_title": ch_title,
            "token_path": str(token_out),
        }, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return 0 if ch_id else 4


if __name__ == "__main__":
    raise SystemExit(main())
