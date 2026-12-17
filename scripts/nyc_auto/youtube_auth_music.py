#!/usr/bin/env python3
"""One-time OAuth for **StateVerge Music MV** uploads → ``data/youtube/token_music.json``.

OAuth for **StateVerge Music** channel (``UCmnxvL9-ei3jM2Br3wBhuUQ``).
Scopes include channel rebrand + legacy video cleanup. Re-run after scope changes.

    cd ~/StateVerge
    python3 scripts/nyc_auto/youtube_auth_music.py

Re-auth after ``invalid_grant``:

    python3 scripts/nyc_auto/youtube_auth_music.py --token ~/StateVerge/data/youtube/token_music.json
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
from youtube_token_paths import OFFICIAL_CLIENT_SECRETS_PATH, OFFICIAL_MUSIC_TOKEN_PATH  # noqa: E402

EXPECTED_MUSIC_CHANNEL_ID = "UCmnxvL9-ei3jM2Br3wBhuUQ"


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
        "channel_brand": "StateVerge Music",
        "youtube_channel_title": "StateVerge Music",
        "expected_channel_id": "UCmnxvL9-ei3jM2Br3wBhuUQ",
        "token_path": str(token_path),
        "client_secrets_path": str(client_secrets),
        "credentials_valid": credentials_valid,
        "channel_title": channel_title,
        "channel_id": channel_id,
        "scopes": list(MUSIC_SCOPES),
        "error": error,
    }
    jpath = CONTROL_CENTER_LOGS / "youtube_auth_status_music_v1.json"
    mpath = CONTROL_CENTER_LOGS / "youtube_auth_status_music_v1.md"
    try:
        jpath.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        lines = [
            "# YouTube StateVerge Music channel auth (v1)",
            "",
            f"- **timestamp**: {ts}",
            f"- **status**: {status}",
            f"- **token_path**: `{token_path}`",
            f"- **channel_title**: {channel_title or '(none)'}",
            f"- **channel_id**: `{channel_id or ''}`",
            "",
            "Authorize once with:",
            "```bash",
            "python3 scripts/nyc_auto/youtube_auth_music.py",
            "```",
        ]
        if error:
            lines.append(f"- **error**: {error}")
        mpath.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"WARN: could not write auth report: {exc}", file=sys.stderr)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--client-secrets", type=Path, default=OFFICIAL_CLIENT_SECRETS_PATH)
    ap.add_argument("--token", type=Path, default=OFFICIAL_MUSIC_TOKEN_PATH)
    args = ap.parse_args()

    secrets = args.client_secrets.expanduser().resolve()
    token_out = args.token.expanduser().resolve()

    if not secrets.is_file():
        print(f"ERROR: client secrets not found: {secrets}", file=sys.stderr)
        _write_reports(
            token_path=token_out,
            client_secrets=secrets,
            credentials_valid=False,
            channel_title="",
            channel_id="",
            status="client_secrets_missing",
            error="client_secrets_not_found",
        )
        return 2

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("ERROR: pip install -r requirements-youtube.txt", file=sys.stderr)
        return 1

    print("=== StateVerge Music MV YouTube OAuth ===")
    print(f"token_out={token_out}")
    print("In the browser, select the channel to rebrand as **StateVerge Music** (not NYC long / Shorts).")

    token_out.parent.mkdir(parents=True, exist_ok=True)
    flow = InstalledAppFlow.from_client_secrets_file(str(secrets), MUSIC_SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent")
    token_out.write_text(creds.to_json(), encoding="utf-8")
    print(f"OK: token saved to {token_out}")

    ch_title = ""
    ch_id = ""
    creds_valid = False
    err_msg = ""
    status = "post_check_failed"

    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        loaded = Credentials.from_authorized_user_file(str(token_out), MUSIC_SCOPES)
        if loaded.expired and loaded.refresh_token:
            loaded.refresh(Request())
        creds_valid = bool(loaded.valid)
        if creds_valid:
            youtube = build("youtube", "v3", credentials=loaded, cache_discovery=False)
            resp = youtube.channels().list(part="snippet", mine=True).execute()
            items = resp.get("items") or []
            if items:
                it0 = items[0]
                ch_id = str(it0.get("id") or "")
                ch_title = str((it0.get("snippet") or {}).get("title") or "")
                print(f"OK: channel_title={ch_title}")
                print(f"OK: channel_id={ch_id}")
                if ch_id != EXPECTED_MUSIC_CHANNEL_ID:
                    status = "wrong_channel"
                    err_msg = (
                        f"Expected StateVerge Music ({EXPECTED_MUSIC_CHANNEL_ID}), "
                        f"got {ch_title!r} ({ch_id}). Re-run and pick the correct channel."
                    )
                    print(f"ERROR: {err_msg}", file=sys.stderr)
                else:
                    status = "ok"
            else:
                status = "no_channel_items"
                err_msg = "channels.list returned no items"
        else:
            status = "credentials_invalid"
    except Exception as exc:  # noqa: BLE001
        err_msg = repr(exc)
        status = "post_check_exception"
        print(f"WARN: post-check failed (token still saved): {exc}")

    _write_reports(
        token_path=token_out,
        client_secrets=secrets,
        credentials_valid=creds_valid,
        channel_title=ch_title,
        channel_id=ch_id,
        status=status,
        error=err_msg,
    )

    if ch_id == EXPECTED_MUSIC_CHANNEL_ID:
        cfg_note = CODE_ROOT / "data" / "youtube" / "music_channel_id.txt"
        try:
            cfg_note.write_text(ch_id + "\n", encoding="utf-8")
            print(f"OK: channel_id saved to {cfg_note}")
        except OSError:
            pass
    return 0 if status == "ok" else 4


if __name__ == "__main__":
    raise SystemExit(main())
