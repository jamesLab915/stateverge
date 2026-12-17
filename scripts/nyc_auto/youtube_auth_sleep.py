#!/usr/bin/env python3
"""One-time OAuth for the **StateVerge Relax & Sleep** channel → ``token_sleep.json``.

Independent ambient/sleep line. Reuses an existing blank (never-uploaded) channel:
when the browser OAuth screen appears, pick that idle channel. The script then
auto-reads the channel's real title + id and writes them into the profile config
and channels_registry.json (no manual entry needed).

    cd ~/StateVerge
    python3 scripts/nyc_auto/youtube_auth_sleep.py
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
from youtube_token_paths import OFFICIAL_CLIENT_SECRETS_PATH, OFFICIAL_SLEEP_TOKEN_PATH  # noqa: E402

CONTROL_CENTER_LOGS = Path.home() / "StateVerge_Control_Center" / "logs"
PROFILE_JSON = CODE_ROOT / "config" / "stateverge_sleep_channel_profile.json"
REGISTRY_JSON = CODE_ROOT / "data" / "youtube" / "channels_registry.json"
CHANNEL_ID_NOTE = CODE_ROOT / "data" / "youtube" / "sleep_channel_id.txt"


def _patch_channel_id(ch_id: str, ch_title: str, token_path: Path) -> None:
    if PROFILE_JSON.is_file():
        data = json.loads(PROFILE_JSON.read_text(encoding="utf-8"))
        data["youtube_channel_id"] = ch_id
        if ch_title:
            data["title"] = ch_title
        PROFILE_JSON.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    if REGISTRY_JSON.is_file():
        reg = json.loads(REGISTRY_JSON.read_text(encoding="utf-8"))
        channels = reg.setdefault("channels", [])
        entry = next((c for c in channels if c.get("id") == "stateverge_sleep"), None)
        if entry is None:
            entry = {"id": "stateverge_sleep"}
            channels.append(entry)
        entry.update(
            {
                "youtube_channel_title": ch_title or entry.get("youtube_channel_title", ""),
                "youtube_channel_id": ch_id,
                "token_path": str(token_path.relative_to(CODE_ROOT))
                if token_path.is_relative_to(CODE_ROOT)
                else str(token_path),
                "channel_profile": "config/stateverge_sleep_channel_profile.json",
                "content": "Relax & Sleep ambient — soft piano + ocean/rain, daytime relax + night deep sleep",
                "content_class": "relax_sleep",
                "auth_script": "scripts/nyc_auto/youtube_auth_sleep.py",
            }
        )
        REGISTRY_JSON.write_text(
            json.dumps(reg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    CHANNEL_ID_NOTE.write_text(ch_id + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--client-secrets", type=Path, default=OFFICIAL_CLIENT_SECRETS_PATH)
    ap.add_argument("--token", type=Path, default=OFFICIAL_SLEEP_TOKEN_PATH)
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

    print("=== StateVerge Relax & Sleep YouTube OAuth ===")
    print(f"token_out={token_out}")
    print("在浏览器里选择那个 **空白(从未上传)的频道** —— 不要选 NYC / Music / 国语 / Public Domain Classic。")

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
            resp = youtube.channels().list(part="snippet,statistics", mine=True).execute()
            items = resp.get("items") or []
            if items:
                ch_id = str(items[0].get("id") or "")
                ch_title = str((items[0].get("snippet") or {}).get("title") or "")
                vids = str((items[0].get("statistics") or {}).get("videoCount") or "?")
                print(f"OK: channel_title={ch_title}")
                print(f"OK: channel_id={ch_id}  videoCount={vids}")
                if vids not in ("0", "?"):
                    print(
                        f"WARN: 选中的频道已有 {vids} 个视频，可能不是你要的空白频道。"
                        "如果选错了，删掉 token 重跑即可。"
                    )
                _patch_channel_id(ch_id, ch_title, token_out)
                print("OK: channel id written to profile + registry")
    except Exception as exc:  # noqa: BLE001
        print(f"WARN: post-check failed (token still saved): {exc}")

    CONTROL_CENTER_LOGS.mkdir(parents=True, exist_ok=True)
    report = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "channel_brand": "StateVerge Relax & Sleep",
        "channel_id": ch_id,
        "channel_title": ch_title,
        "token_path": str(token_out),
    }
    (CONTROL_CENTER_LOGS / "youtube_auth_status_sleep_v1.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return 0 if ch_id else 4


if __name__ == "__main__":
    raise SystemExit(main())
