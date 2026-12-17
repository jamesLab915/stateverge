#!/usr/bin/env python3
"""Upload one **vertical Short** to **StateVerge Deep Focus** via ``token_sleep.json``.

Deep Focus Lab raw Shorts must use this script — **not** ``youtube_upload_direct_sleep.py``
(which is for 1+ hour relax/sleep long-form only).

Same channel OAuth as long-form sleep, but ``channel_type=short`` so YouTube puts the
video on the Shorts shelf (not as a regular long video with NYC metadata).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import uuid
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

from channel_guard import assert_sleep_channel_short_upload_context  # noqa: E402
from shorts_upload_helpers import build_direct_upload_metadata  # noqa: E402
from youtube_token_paths import resolve_client_secrets, resolve_sleep_upload_token  # noqa: E402
from youtube_upload import upload_from_package_directory  # noqa: E402

STAGING_ROOT = Path.home() / "StateVerge" / "data" / "youtube_sleep_short_upload_staging"

DEFAULT_TAGS = (
    "Shorts,relaxing music,sleep music,deep sleep,ambient music,worship instrumental,"
    "calm music,meditation,study music,focus music,Deep Focus Lab"
)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--description", default="")
    ap.add_argument("--tags", default=DEFAULT_TAGS)
    ap.add_argument("--privacy", choices=("private", "unlisted", "public"), default="private")
    ap.add_argument("--allow-public", action="store_true")
    ap.add_argument("--token", type=Path, default=None)
    ap.add_argument("--client-secrets", type=Path, default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force-reupload", action="store_true")
    ap.add_argument("--publish-at", default="", help="ISO8601 UTC schedule publish.")
    args = ap.parse_args()

    if args.privacy == "public" and not args.allow_public:
        print("ERROR: public requires --allow-public.", file=sys.stderr)
        return 3

    video = args.video.expanduser().resolve()
    if not video.is_file():
        print(f"ERROR: not a file: {video}", file=sys.stderr)
        return 2

    token_path, warns = resolve_sleep_upload_token(args.token)
    if not token_path.is_file():
        print(f"ERROR: token missing (run youtube_auth_sleep.py): {token_path}", file=sys.stderr)
        return 2

    guard = assert_sleep_channel_short_upload_context(video, token_path)
    if guard:
        print(json.dumps(guard, indent=2, ensure_ascii=False), file=sys.stderr)
        return 6

    sec = resolve_client_secrets(args.client_secrets)
    token_used = str(token_path)
    sec_used = str(sec)

    tit = (args.title or "").strip() or video.stem
    desc = (args.description or "").strip()
    tags_line = (args.tags or "").strip()
    meta = build_direct_upload_metadata(
        video=video,
        title=tit,
        description=desc,
        tags_line=tags_line,
        privacy=args.privacy,
        default_language="en",
        upload_surface="channel_short",
    )
    tit = meta["title"]
    desc = meta["description"]
    tags_line = ", ".join(meta.get("tags") or [])

    print("=== youtube_upload_direct_sleep_shorts (Deep Focus Lab Short) ===")
    print("channel=StateVerge Deep Focus (Shorts shelf)")
    print(f"video={video}")
    print(f"token_path_used={token_used}")
    print(f"privacy={args.privacy} dry_run={args.dry_run}")
    for w in warns:
        print(f"WARNING: {w}")

    STAGING_ROOT.mkdir(parents=True, exist_ok=True)
    pkg = STAGING_ROOT / f"sleep_short_{uuid.uuid4().hex[:12]}"
    pkg.mkdir(parents=True, exist_ok=True)

    (pkg / "selected_video_path.txt").write_text(str(video) + "\n", encoding="utf-8")
    (pkg / "description.txt").write_text(desc, encoding="utf-8")
    if tags_line:
        (pkg / "tags.txt").write_text(tags_line, encoding="utf-8")
    (pkg / "youtube_metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    res = upload_from_package_directory(
        pkg,
        privacy=args.privacy,
        allow_public=args.allow_public,
        title=tit,
        description=desc,
        tags_str=tags_line or None,
        category_id="10",
        dry_run=args.dry_run,
        token_path=token_path,
        client_secrets=sec,
        force_reupload=args.force_reupload,
        publish_at=args.publish_at,
        allow_test_assets=False,
        token_path_used=token_used,
        client_secrets_path_used=sec_used,
        channel_type="short",
    )

    if res.ok:
        if res.status == "success" and res.video_id:
            payload = {
                "ok": True,
                "video_id": res.video_id,
                "url": f"https://www.youtube.com/watch?v={res.video_id}",
                "title": res.title,
                "privacy": res.privacy,
                "channel": "StateVerge Deep Focus",
                "upload_surface": "channel_short",
                "token_path_used": token_used,
            }
            print(json.dumps(payload, indent=2, ensure_ascii=False))
            shutil.rmtree(pkg, ignore_errors=True)
        elif res.status == "dry_run":
            print("OK: dry-run complete (no upload).")
            print(f"(staging kept: {pkg})")
        return 0

    err_payload = {
        "ok": False,
        "status": res.status,
        "error": res.error,
        "token_path_used": token_used,
        "upload_surface": "channel_short",
    }
    print(json.dumps(err_payload, indent=2, ensure_ascii=False), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
