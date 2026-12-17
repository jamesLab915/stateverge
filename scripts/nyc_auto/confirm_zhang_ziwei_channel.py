#!/usr/bin/env python3
"""Verify OAuth token is authorized for **张子维 Ziwei Zhang** (repurposed ``token_shorts.json``)."""
from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from nyc_common import CODE_ROOT  # noqa: E402
from youtube_token_paths import OFFICIAL_ZHANG_ZIWEI_TOKEN_PATH  # noqa: E402
from youtube_upload import _load_credentials  # noqa: E402

DEFAULT_SECRETS = CODE_ROOT / ".secrets" / "youtube" / "client_secrets.json"
ENV_CHANNEL_ID = "STATEVERGE_ZHANG_ZIWEI_CHANNEL_ID"
PROFILE_PATH = CODE_ROOT / "config" / "stateverge_zhang_ziwei_channel_profile.json"


@dataclass
class ZiweiChannelConfirm:
    ok: bool
    youtube_channel_title: str = ""
    youtube_channel_id: str = ""
    confirm_zhang_ziwei_channel_ok: bool = False
    block_reason: str = ""
    detail: str = ""


def _profile_channel_id() -> str:
    try:
        prof = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
        return str(prof.get("youtube_channel_id") or "").strip()
    except (OSError, json.JSONDecodeError):
        return ""


def _channel_title_is_ziwei(title: str) -> bool:
    t = (title or "").strip().lower()
    if not t:
        return False
    markers = ("国语音乐", "张子维", "ziwei", "zi wei", "国语", "华语")
    return any(m.lower() in t for m in markers)


def confirm_zhang_ziwei_channel(
    *,
    token_path: Path,
    client_secrets: Path,
    expected_channel_id: str | None = None,
) -> ZiweiChannelConfirm:
    token_path = token_path.expanduser().resolve()
    client_secrets = client_secrets.expanduser().resolve()
    if not token_path.is_file():
        return ZiweiChannelConfirm(
            ok=False,
            block_reason="missing_token_zhang_ziwei",
            detail=str(token_path),
        )
    exp_id = (
        (expected_channel_id or os.environ.get(ENV_CHANNEL_ID) or _profile_channel_id() or "")
        .strip()
    )
    try:
        creds = _load_credentials(token_path, client_secrets)
    except Exception as exc:  # noqa: BLE001
        return ZiweiChannelConfirm(
            ok=False,
            block_reason="zhang_ziwei_oauth_invalid",
            detail=str(exc)[:500],
        )

    try:
        from googleapiclient.discovery import build
    except ImportError:
        return ZiweiChannelConfirm(
            ok=False,
            block_reason="missing_google_api_libs",
            detail="pip install -r requirements-youtube.txt",
        )

    title = ""
    cid = ""
    try:
        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        resp = yt.channels().list(part="snippet", mine=True).execute()
        items = resp.get("items") or []
        if not items:
            return ZiweiChannelConfirm(
                ok=False,
                block_reason="zhang_ziwei_channel_confirmation_failed",
                detail="channels.list returned no items",
            )
        snip = (items[0].get("snippet") or {}) if isinstance(items[0], dict) else {}
        title = str(snip.get("title") or "")
        cid = str(items[0].get("id") or "")
    except Exception as exc:  # noqa: BLE001
        return ZiweiChannelConfirm(
            ok=False,
            block_reason="zhang_ziwei_channel_confirmation_failed",
            detail=str(exc)[:500],
        )

    id_ok = bool(exp_id and cid == exp_id)
    title_ok = _channel_title_is_ziwei(title)
    ok = id_ok or title_ok
    return ZiweiChannelConfirm(
        ok=ok,
        youtube_channel_title=title,
        youtube_channel_id=cid,
        confirm_zhang_ziwei_channel_ok=ok,
        block_reason="" if ok else "zhang_ziwei_channel_confirmation_failed",
        detail="" if ok else f"title={title!r} id={cid!r} expected_id={exp_id!r}",
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="Confirm OAuth channel is 张子维 (not Shorts/long).")
    ap.add_argument("--token", type=Path, default=OFFICIAL_ZHANG_ZIWEI_TOKEN_PATH)
    ap.add_argument("--client-secrets", type=Path, default=DEFAULT_SECRETS)
    ap.add_argument("--expected-channel-id", default=None)
    args = ap.parse_args()
    res = confirm_zhang_ziwei_channel(
        token_path=args.token,
        client_secrets=args.client_secrets,
        expected_channel_id=args.expected_channel_id,
    )
    print(
        "confirm_zhang_ziwei_channel_ok=%s title=%r id=%r block_reason=%r detail=%r"
        % (
            res.confirm_zhang_ziwei_channel_ok,
            res.youtube_channel_title,
            res.youtube_channel_id,
            res.block_reason,
            res.detail,
        )
    )
    return 0 if res.ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
