#!/usr/bin/env python3
"""One-time OAuth for **StateVerge Music 国语** → ``data/youtube/token_music_zh.json``.

独立国语频道，与英文 StateVerge Music（``token_music.json``）分流。

    cd ~/StateVerge
    python3 scripts/nyc_auto/youtube_auth_music_zh.py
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
from youtube_token_paths import OFFICIAL_CLIENT_SECRETS_PATH, OFFICIAL_MUSIC_ZH_TOKEN_PATH  # noqa: E402

CONTROL_CENTER_LOGS = Path.home() / "StateVerge_Control_Center" / "logs"


def _write_reports(
    *,
    token_path: Path,
    client_secrets: Path,
    credentials_valid: bool,
    channel_title: str,
    channel_id: str,
    status: str,
    error: str = "",
) -> None:
    CONTROL_CENTER_LOGS.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "timestamp": ts,
        "status": status,
        "channel_brand": "StateVerge Music 国语",
        "youtube_channel_title": "StateVerge Music 国语",
        "token_path": str(token_path),
        "client_secrets_path": str(client_secrets),
        "credentials_valid": credentials_valid,
        "channel_title": channel_title,
        "channel_id": channel_id,
        "scopes": list(MUSIC_SCOPES),
        "error": error,
    }
    jpath = CONTROL_CENTER_LOGS / "youtube_auth_status_music_zh_v1.json"
    try:
        jpath.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError as exc:
        print(f"WARN: could not write auth report: {exc}", file=sys.stderr)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--client-secrets", type=Path, default=OFFICIAL_CLIENT_SECRETS_PATH)
    ap.add_argument("--token", type=Path, default=OFFICIAL_MUSIC_ZH_TOKEN_PATH)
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

    print("=== StateVerge Music 国语 YouTube OAuth ===")
    print(f"token_out={token_out}")
    print("在浏览器中选择要用于 **StateVerge Music 国语** 的 YouTube 频道。")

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
    except Exception as exc:  # noqa: BLE001
        print(f"WARN: post-check failed (token still saved): {exc}")

    _write_reports(
        token_path=token_out,
        client_secrets=secrets,
        credentials_valid=bool(ch_id),
        channel_title=ch_title,
        channel_id=ch_id,
        status="ok" if ch_id else "post_check_failed",
    )

    if ch_id:
        note = CODE_ROOT / "data" / "youtube" / "music_zh_channel_id.txt"
        try:
            note.write_text(ch_id + "\n", encoding="utf-8")
            cfg_path = Path("/Volumes/SV_CACHE/stateverge_music_zh_channel_auto/config.json")
            if cfg_path.is_file():
                cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
                cfg["youtube_channel_id"] = ch_id
                cfg["youtube_channel_title"] = ch_title or cfg.get("youtube_channel_title")
                cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                print(f"OK: updated {cfg_path}")
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
