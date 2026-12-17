#!/usr/bin/env python3
"""Set a custom thumbnail on a Deep Focus Lab video (after channel phone-verification).

Custom thumbnails require the YouTube account to be verified (youtube.com/verify).
Until then YouTube returns 403 and auto-picks a frame.

    cd ~/StateVerge
    python3 scripts/nyc_auto/set_sleep_video_thumbnail.py \
        --video-id S5SxWa8nSh0 \
        --image /Volumes/SV_CACHE/sleep_deliverables/60602026_05_20_21_01_31_IMG_2421_deep_sleep.jpg

Repeat --video-id/--image pairs to set several at once:
    ... --video-id AAA --image a.jpg --video-id BBB --image b.jpg
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
for p in (_SCRIPT_DIR.parent, _SCRIPT_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from youtube_token_paths import OFFICIAL_SLEEP_TOKEN_PATH, resolve_client_secrets  # noqa: E402
from youtube_upload import _load_credentials, set_thumbnail  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video-id", action="append", default=[], required=True)
    ap.add_argument("--image", action="append", type=Path, default=[], required=True)
    ap.add_argument("--token", type=Path, default=OFFICIAL_SLEEP_TOKEN_PATH)
    args = ap.parse_args()

    if len(args.video_id) != len(args.image):
        print("ERROR: number of --video-id and --image must match.", file=sys.stderr)
        return 2

    token_path = args.token.expanduser().resolve()
    if not token_path.is_file():
        print(f"ERROR: token missing: {token_path}", file=sys.stderr)
        return 2

    try:
        from googleapiclient.discovery import build
        from googleapiclient.errors import HttpError
    except ImportError:
        print("ERROR: pip install -r requirements-youtube.txt", file=sys.stderr)
        return 1

    sec = resolve_client_secrets(None)
    creds = _load_credentials(token_path, sec)
    youtube = build("youtube", "v3", credentials=creds, cache_discovery=False)

    rc = 0
    for vid, img in zip(args.video_id, args.image):
        img = img.expanduser().resolve()
        if not img.is_file():
            print(f"SKIP {vid}: image not found {img}", file=sys.stderr)
            rc = 1
            continue
        try:
            set_thumbnail(youtube, vid, img)
            print(f"OK {vid} <- {img.name}")
        except HttpError as exc:
            status = int(getattr(exc.resp, "status", 0) or 0)
            if status == 403:
                print(f"FAIL {vid}: 403 — 频道还没手机验证 (youtube.com/verify)。", file=sys.stderr)
            else:
                print(f"FAIL {vid}: {exc}", file=sys.stderr)
            rc = 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
