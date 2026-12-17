#!/usr/bin/env python3
"""Set the YouTube **branding watermark** on the Deep Focus Lab (Relax & Sleep) channel.

This is the YouTube Studio "Video watermark" (floating corner overlay with a
subscribe button) — set once per channel via the API. It is NOT burned into the
video files.

Uses the same SV red-S brand mark as the NYC channel, transparent 800x800 square.

    cd ~/StateVerge
    python3 scripts/nyc_auto/set_youtube_sleep_channel_watermark.py            # bottom-right
    python3 scripts/nyc_auto/set_youtube_sleep_channel_watermark.py --dry-run
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent
_NYC = Path(__file__).resolve().parent
for p in (_SCRIPTS, _NYC):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from youtube_token_paths import (  # noqa: E402
    OFFICIAL_SLEEP_TOKEN_PATH,
    resolve_client_secrets,
)
from youtube_upload import _load_credentials  # noqa: E402

_REPO = Path(__file__).resolve().parent.parent.parent
_SV_ROOT = _REPO / "assets" / "branding" / "stateverge_watermark_sv"
_DEFAULT_SQUARE = _SV_ROOT / "transparent_png" / "stateverge_channel_watermark_800.png"
_FALLBACK_SQUARE = _SV_ROOT / "full_color" / "stateverge_channel_watermark_800.png"
_PROFILE = _REPO / "config" / "stateverge_sleep_channel_profile.json"


def _utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _expected_channel_id() -> str:
    try:
        return str(json.loads(_PROFILE.read_text(encoding="utf-8")).get("youtube_channel_id") or "").strip()
    except (OSError, json.JSONDecodeError):
        return ""


def _watermark_metadata(*, position: str, channel_id: str) -> dict:
    corner = {
        "top_left": "topLeft",
        "top_right": "topRight",
        "bottom_left": "bottomLeft",
        "bottom_right": "bottomRight",
    }.get(position.strip().lower(), "bottomRight")
    return {
        "position": {"type": "corner", "cornerPosition": corner},
        "timing": {"type": "offsetFromStart", "offsetMs": 0, "durationMs": 24 * 60 * 60 * 1000},
        "targetChannelId": channel_id,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--image", type=Path, default=_DEFAULT_SQUARE, help="Square PNG (>=150x150, transparent).")
    ap.add_argument("--token", type=Path, default=OFFICIAL_SLEEP_TOKEN_PATH)
    ap.add_argument(
        "--position",
        choices=("top_left", "top_right", "bottom_left", "bottom_right"),
        default="bottom_right",
    )
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    token_path = args.token.expanduser().resolve()
    if not token_path.is_file():
        print(f"ERROR: token not found (run youtube_auth_sleep.py first): {token_path}", file=sys.stderr)
        return 2

    img = args.image.expanduser().resolve()
    if not img.is_file():
        if _FALLBACK_SQUARE.is_file():
            img = _FALLBACK_SQUARE
        else:
            print(f"ERROR: watermark image not found: {img}", file=sys.stderr)
            return 2

    try:
        from googleapiclient.discovery import build
        from googleapiclient.errors import HttpError
        from googleapiclient.http import MediaFileUpload
    except ImportError:
        print("ERROR: pip install -r requirements-youtube.txt", file=sys.stderr)
        return 1

    sec = resolve_client_secrets(None)
    creds = _load_credentials(token_path, sec)
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)
    ch = youtube.channels().list(part="snippet", mine=True).execute()
    items = ch.get("items") or []
    if not items:
        print("ERROR:no_channel_for_token", file=sys.stderr)
        return 1
    channel_id = str(items[0].get("id") or "")
    title = str((items[0].get("snippet") or {}).get("title") or "")

    exp = _expected_channel_id()
    if exp and channel_id != exp:
        print(f"ERROR: token channel {channel_id} ({title!r}) != expected sleep channel {exp}.", file=sys.stderr)
        print("       拿错频道的 token 了，确认 token_sleep.json 是 Deep Focus Lab 的授权。", file=sys.stderr)
        return 4

    meta = _watermark_metadata(position=args.position, channel_id=channel_id)
    report = {
        "updated_at": _utc(),
        "channel_id": channel_id,
        "channel_title": title,
        "token_path": str(token_path),
        "image_path": str(img),
        "position": args.position,
        "watermark_metadata": meta,
        "dry_run": bool(args.dry_run),
    }
    print(f"CHANNEL_ID={channel_id}")
    print(f"CHANNEL_TITLE={title}")
    print(f"WATERMARK_IMAGE={img}")
    print(f"WATERMARK_POSITION={args.position}")

    if args.dry_run:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        print("WATERMARK_DRY_RUN=true")
        return 0

    try:
        try:
            youtube.watermarks().unset(channelId=channel_id).execute()
        except HttpError as unset_exc:
            if int(getattr(unset_exc.resp, "status", 0) or 0) not in (204, 404):
                print(f"WARNING:watermark_unset:{unset_exc}", file=sys.stderr)
        media = MediaFileUpload(str(img), mimetype="image/png", resumable=True)
        youtube.watermarks().set(channelId=channel_id, media_body=media, body=meta).execute()
    except HttpError as exc:
        if int(getattr(exc.resp, "status", 0) or 0) == 204:
            pass
        else:
            print(f"ERROR:youtube_api:{exc}", file=sys.stderr)
            try:
                body = json.loads(exc.content.decode("utf-8", errors="replace"))
                print(json.dumps(body, indent=2, ensure_ascii=False), file=sys.stderr)
            except Exception:  # noqa: BLE001
                pass
            return 1

    report["status"] = "ok"
    out_dir = Path.home() / "StateVerge_Control_Center" / "logs"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_json = out_dir / "youtube_sleep_channel_watermark_sv_v1.json"
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print("YOUTUBE_CHANNEL_WATERMARK_SET=true")
    print(f"REPORT_PATH={out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
