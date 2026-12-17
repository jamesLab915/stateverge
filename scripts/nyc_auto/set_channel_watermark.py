#!/usr/bin/env python3
"""Set the unified StateVerge branding watermark on ANY channel (YouTube API, not burned into video).

Applies the same SV watermark image (assets/branding/stateverge_watermark_sv) to whatever
channel a given OAuth token authorizes. Use to give every StateVerge channel one identical
native video watermark. watermarks().set is YouTube's branding overlay — nothing is re-encoded
into the uploaded video files.

Usage:
  python3 set_channel_watermark.py --token data/youtube/token_music.json --dry-run
  python3 set_channel_watermark.py --token data/youtube/token_music.json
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

from youtube_token_paths import resolve_client_secrets  # noqa: E402
from youtube_upload import _load_credentials  # noqa: E402

_REPO = Path(__file__).resolve().parent.parent.parent
_SV_ROOT = _REPO / "assets" / "branding" / "stateverge_watermark_sv"
_DEFAULT_IMAGE = _SV_ROOT / "transparent_png" / "stateverge_channel_watermark_800.png"
_FALLBACK_IMAGE = _SV_ROOT / "full_color" / "stateverge_channel_watermark_800.png"


def _utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _watermark_metadata(*, position: str, channel_id: str) -> dict:
    corner = {
        "top_left": "topLeft",
        "top_right": "topRight",
        "bottom_left": "bottomLeft",
        "bottom_right": "bottomRight",
    }.get(position.strip().lower(), "topLeft")
    return {
        "position": {"type": "corner", "cornerPosition": corner},
        "timing": {"type": "offsetFromStart", "offsetMs": 0, "durationMs": 24 * 60 * 60 * 1000},
        "targetChannelId": channel_id,
    }


def _resolve_image(arg: Path | None) -> Path:
    if arg and arg.is_file():
        return arg
    for cand in (_DEFAULT_IMAGE, _FALLBACK_IMAGE):
        if cand.is_file():
            return cand
    raise FileNotFoundError(f"no SV watermark image found under {_SV_ROOT}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--token", type=Path, required=True, help="OAuth token JSON for the target channel")
    ap.add_argument("--image", type=Path, default=None, help="Override watermark PNG (default: unified SV 800px)")
    ap.add_argument(
        "--position",
        choices=("top_left", "top_right", "bottom_left", "bottom_right"),
        default="top_left",
    )
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    token_path = args.token.expanduser().resolve()
    if not token_path.is_file():
        print(f"ERROR:token_not_found:{token_path}", file=sys.stderr)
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

    img = _resolve_image(args.image.expanduser().resolve() if args.image else None)
    meta = _watermark_metadata(position=args.position, channel_id=channel_id)

    print(f"TOKEN={token_path}")
    print(f"CHANNEL_ID={channel_id}")
    print(f"CHANNEL_TITLE={title}")
    print(f"WATERMARK_IMAGE={img}")
    print(f"WATERMARK_POSITION={args.position}")

    if args.dry_run:
        print("WATERMARK_DRY_RUN=true")
        return 0

    try:
        # Note: watermarks.set overwrites any existing watermark, so no unset is needed.
        # (watermarks.unset requires the youtubepartner scope; force-ssl is enough for set.)
        media = MediaFileUpload(str(img), mimetype="image/png", resumable=False)
        youtube.watermarks().set(channelId=channel_id, media_body=media, body=meta).execute()
    except HttpError as exc:
        if int(getattr(exc.resp, "status", 0) or 0) == 204:
            pass
        else:
            print(f"ERROR:youtube_api:{exc}", file=sys.stderr)
            try:
                print(json.dumps(json.loads(exc.content.decode("utf-8", "replace")), indent=2, ensure_ascii=False), file=sys.stderr)
            except Exception:  # noqa: BLE001
                pass
            return 1

    report = {
        "updated_at": _utc(),
        "channel_id": channel_id,
        "channel_title": title,
        "token_path": str(token_path),
        "image_path": str(img),
        "position": args.position,
        "status": "ok",
    }
    out_dir = Path.home() / "StateVerge_Control_Center" / "logs"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_json = out_dir / f"youtube_watermark_{token_path.stem}.json"
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    print("YOUTUBE_CHANNEL_WATERMARK_SET=true")
    print(f"REPORT_PATH={out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
