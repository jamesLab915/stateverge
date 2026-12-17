#!/usr/bin/env python3
"""Upload one MV to **StateVerge Music 国语** via ``token_music_zh.json``.

与英文 ``youtube_upload_direct_music.py`` 相同流程，独立 token，禁止混用。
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

from channel_guard import (  # noqa: E402
    assert_music_zh_channel_short_upload_context,
    assert_music_zh_upload_context,
)
from shorts_upload_helpers import build_direct_upload_metadata, resolve_upload_channel_type  # noqa: E402
from youtube_token_paths import resolve_client_secrets, resolve_music_zh_upload_token  # noqa: E402
from youtube_upload import upload_from_package_directory  # noqa: E402

STAGING_ROOT = Path.home() / "StateVerge" / "data" / "youtube_music_zh_direct_upload_staging"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--description", default="")
    ap.add_argument(
        "--tags",
        default="StateVerge,StateVerge Music,国语音乐,华语音乐,中文MV,原创音乐,NYC Music,James-SV,Fiona-SV",
    )
    ap.add_argument("--privacy", choices=("private", "unlisted", "public"), default="public")
    ap.add_argument("--allow-public", action="store_true")
    ap.add_argument("--token", type=Path, default=None)
    ap.add_argument("--client-secrets", type=Path, default=None)
    ap.add_argument("--thumbnail", type=Path, default=None, help="Optional JPG/PNG to set as the video thumbnail.")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force-reupload", action="store_true")
    ap.add_argument("--publish-at", default="", help="ISO8601 UTC (e.g. 2026-06-22T13:00:00Z) to schedule publish.")
    args = ap.parse_args()
    if args.privacy == "public":
        args.allow_public = True

    video = args.video.expanduser().resolve()
    if not video.is_file():
        print(f"ERROR: not a file: {video}", file=sys.stderr)
        return 2

    token_path, warns = resolve_music_zh_upload_token(args.token)
    tit = (args.title or "").strip() or video.stem
    desc = (args.description or "").strip()
    tags_line = (args.tags or "").strip()
    meta = build_direct_upload_metadata(
        video=video,
        title=tit,
        description=desc,
        tags_line=tags_line,
        privacy=args.privacy,
        default_language="zh-CN",
    )
    channel_type = resolve_upload_channel_type(video, meta)
    guard = (
        assert_music_zh_channel_short_upload_context(video, token_path)
        if channel_type == "short"
        else assert_music_zh_upload_context(video, token_path)
    )
    if guard:
        print(json.dumps(guard, indent=2, ensure_ascii=False), file=sys.stderr)
        return 6
    sec = resolve_client_secrets(args.client_secrets)
    token_used = str(token_path)
    sec_used = str(sec)

    print("=== youtube_upload_direct_music_zh ===")
    print(f"video={video}")
    print(f"token_path_used={token_used}")
    for w in warns:
        print(f"WARNING: {w}")

    STAGING_ROOT.mkdir(parents=True, exist_ok=True)
    pkg = STAGING_ROOT / f"music_zh_direct_{uuid.uuid4().hex[:12]}"
    pkg.mkdir(parents=True, exist_ok=True)

    tit = meta["title"]
    desc = meta["description"]
    tags_line = ", ".join(meta.get("tags") or [])
    (pkg / "selected_video_path.txt").write_text(str(video) + "\n", encoding="utf-8")
    if desc:
        (pkg / "description.txt").write_text(desc, encoding="utf-8")
    if tags_line:
        (pkg / "tags.txt").write_text(tags_line, encoding="utf-8")

    (pkg / "youtube_metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    thumb_path = None
    if args.thumbnail:
        tp = args.thumbnail.expanduser().resolve()
        if not tp.is_file():
            print(f"ERROR: thumbnail not a file: {tp}", file=sys.stderr)
            return 2
        thumb_path = pkg / "thumbnail_text.jpg"
        shutil.copyfile(tp, thumb_path)

    res = upload_from_package_directory(
        pkg,
        privacy=args.privacy,
        allow_public=args.allow_public,
        title=tit,
        description=desc or None,
        tags_str=tags_line or None,
        dry_run=args.dry_run,
        token_path=token_path,
        client_secrets=sec,
        thumbnail=thumb_path,
        force_reupload=args.force_reupload,
        publish_at=args.publish_at,
        allow_test_assets=False,
        token_path_used=token_used,
        client_secrets_path_used=sec_used,
        channel_type=channel_type,
    )

    if res.ok:
        if res.status == "success" and res.video_id:
            payload = {
                "ok": True,
                "video_id": res.video_id,
                "url": f"https://www.youtube.com/watch?v={res.video_id}",
                "title": res.title,
                "privacy": res.privacy,
                "token_path_used": token_used,
                "channel": "StateVerge Music 国语",
            }
            print(json.dumps(payload, indent=2, ensure_ascii=False))
            shutil.rmtree(pkg, ignore_errors=True)
        elif res.status == "dry_run":
            print("OK: dry-run complete (no upload).")
        return 0

    err_payload = {"ok": False, "status": res.status, "error": res.error, "token_path_used": token_used}
    print(json.dumps(err_payload, indent=2, ensure_ascii=False), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
