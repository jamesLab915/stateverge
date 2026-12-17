#!/usr/bin/env python3
"""Upload one MV to **张子维 Ziwei Zhang** via ``token_shorts.json`` (repurposed Shorts slot).

Same staging flow as ``youtube_upload_direct_music.py``; horizontal cinematic MV only.

Examples::

    python3 scripts/nyc_auto/youtube_upload_direct_zhang_ziwei.py \\
      --video /Volumes/SV_CACHE/renders/zhang_ziwei_mvs/wangbei_gaojia_final.mp4 \\
      --title "张子维 — 《望北高架》| 国语音乐" \\
      --privacy unlisted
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

from channel_guard import assert_zhang_ziwei_upload_context  # noqa: E402
from youtube_token_paths import (  # noqa: E402
    resolve_client_secrets,
    resolve_zhang_ziwei_upload_token,
)
from youtube_upload import upload_from_package_directory  # noqa: E402

STAGING_ROOT = Path.home() / "StateVerge" / "data" / "youtube_zhang_ziwei_direct_upload_staging"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", type=Path, required=True, help="Absolute path to final MV mp4.")
    ap.add_argument("--title", default="", help="YouTube title.")
    ap.add_argument("--description", default="", help="YouTube description.")
    ap.add_argument(
        "--tags",
        default="国语音乐,张子维,Ziwei Zhang,华语歌曲,城市民谣,原创音乐,NYC,国语歌曲,StateVerge Music",
        help="Comma-separated tags.",
    )
    ap.add_argument("--privacy", choices=("private", "unlisted", "public"), default="unlisted")
    ap.add_argument("--allow-public", action="store_true")
    ap.add_argument("--token", type=Path, default=None)
    ap.add_argument("--client-secrets", type=Path, default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force-reupload", action="store_true")
    args = ap.parse_args()
    if args.privacy == "public" and not args.allow_public:
        print("ERROR: public requires --allow-public.", file=sys.stderr)
        return 3

    video = args.video.expanduser().resolve()
    if not video.is_file():
        print(f"ERROR: not a file: {video}", file=sys.stderr)
        return 2

    token_path, warns = resolve_zhang_ziwei_upload_token(args.token)
    guard = assert_zhang_ziwei_upload_context(video, token_path)
    if guard:
        print(json.dumps(guard, indent=2, ensure_ascii=False), file=sys.stderr)
        return 6
    sec = resolve_client_secrets(args.client_secrets)
    token_used = str(token_path)
    sec_used = str(sec)

    print("=== youtube_upload_direct_zhang_ziwei ===")
    print(f"video={video}")
    print(f"token_path_used={token_used}")
    print(f"client_secrets_path_used={sec_used}")
    print(f"privacy={args.privacy} dry_run={args.dry_run}")
    for w in warns:
        print(f"WARNING: {w}")

    STAGING_ROOT.mkdir(parents=True, exist_ok=True)
    pkg = STAGING_ROOT / f"ziwei_direct_{uuid.uuid4().hex[:12]}"
    pkg.mkdir(parents=True, exist_ok=True)

    tit = (args.title or "").strip() or video.stem
    desc = (args.description or "").strip()

    (pkg / "selected_video_path.txt").write_text(str(video) + "\n", encoding="utf-8")
    if desc:
        (pkg / "description.txt").write_text(desc, encoding="utf-8")
    tags_line = (args.tags or "").strip()
    if tags_line:
        (pkg / "tags.txt").write_text(tags_line, encoding="utf-8")

    meta = {
        "snippet": {
            "title": tit,
            "description": desc,
            "tags": [t.strip() for t in tags_line.split(",") if t.strip()],
            "categoryId": "10",
            "defaultLanguage": "zh-CN",
        },
        "status": {"privacyStatus": args.privacy},
    }
    (pkg / "youtube_metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    res = upload_from_package_directory(
        pkg,
        privacy=args.privacy,
        allow_public=args.allow_public,
        title=tit,
        description=desc or None,
        tags_str=args.tags,
        dry_run=args.dry_run,
        token_path=token_path,
        client_secrets=sec,
        force_reupload=args.force_reupload,
        allow_test_assets=False,
        token_path_used=token_used,
        client_secrets_path_used=sec_used,
    )

    if res.ok:
        if res.status == "success" and res.video_id:
            payload = {
                "status": "success",
                "video_id": res.video_id,
                "title": tit,
                "token_path_used": token_used,
                "video": str(video),
            }
            (pkg / "upload_result.json").write_text(
                json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
            )
        print(json.dumps({"ok": True, "status": res.status, "video_id": res.video_id}, ensure_ascii=False))
        return 0
    print(f"ERROR: {res.error or res.status}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
