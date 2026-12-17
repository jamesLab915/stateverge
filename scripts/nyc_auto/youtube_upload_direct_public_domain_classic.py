#!/usr/bin/env python3
"""Upload one MV to **StateVerge Public Domain Classic** via ``token_public_domain_classic.json``.

Public domain cover content only — never use ``token_music.json`` (James/Fiona originals).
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
    assert_pd_classic_channel_short_upload_context,
    assert_pd_classic_upload_context,
)
from shorts_upload_helpers import build_direct_upload_metadata, infer_video_type, resolve_upload_channel_type  # noqa: E402
from youtube_token_paths import resolve_client_secrets, resolve_pd_classic_upload_token  # noqa: E402
from youtube_upload import upload_from_package_directory  # noqa: E402

STAGING_ROOT = Path.home() / "StateVerge" / "data" / "youtube_pd_classic_direct_upload_staging"

DEFAULT_TAGS = (
    "StateVerge,Public Domain,Classical Music,Hymns,Study Music,NYC Music,"
    "Relaxing Music,Lo-Fi,AIMusic,4K NYC,Worship Music,Folk Music,Jazz"
)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--description", default="")
    ap.add_argument("--tags", default=DEFAULT_TAGS)
    ap.add_argument("--privacy", choices=("private", "unlisted", "public"), default="public")
    ap.add_argument("--allow-public", action="store_true")
    ap.add_argument("--token", type=Path, default=None)
    ap.add_argument("--client-secrets", type=Path, default=None)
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

    token_path, warns = resolve_pd_classic_upload_token(args.token)
    tit = (args.title or "").strip() or video.stem
    desc = (args.description or "").strip()
    if not desc and infer_video_type(video) != "short":
        desc = (
            f"{tit}\n\n"
            "Public domain composition · AI reimagined arrangement · NYC cinematic visuals.\n"
            "Altered or synthetic content disclosed.\n\n"
            "#StateVerge #PublicDomain #ClassicalMusic #NYCMusic"
        )
    tags_line = (args.tags or "").strip()
    meta = build_direct_upload_metadata(
        video=video,
        title=tit,
        description=desc,
        tags_line=tags_line,
        privacy=args.privacy,
        default_language="en",
    )
    channel_type = resolve_upload_channel_type(video, meta)
    guard = (
        assert_pd_classic_channel_short_upload_context(video, token_path)
        if channel_type == "short"
        else assert_pd_classic_upload_context(video, token_path)
    )
    if guard:
        print(json.dumps(guard, indent=2, ensure_ascii=False), file=sys.stderr)
        return 6
    sec = resolve_client_secrets(args.client_secrets)

    print("=== youtube_upload_direct_public_domain_classic ===")
    print(f"video={video}")
    print(f"token_path_used={token_path}")
    for w in warns:
        print(f"WARNING: {w}")

    STAGING_ROOT.mkdir(parents=True, exist_ok=True)
    pkg = STAGING_ROOT / f"pd_classic_{uuid.uuid4().hex[:12]}"
    pkg.mkdir(parents=True, exist_ok=True)

    tit = meta["title"]
    desc = meta["description"]
    tags_line = ", ".join(meta.get("tags") or [])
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
        description=desc or None,
        tags_str=tags_line or None,
        dry_run=args.dry_run,
        token_path=token_path,
        client_secrets=sec,
        force_reupload=args.force_reupload,
        publish_at=args.publish_at,
        allow_test_assets=False,
        token_path_used=str(token_path),
        client_secrets_path_used=str(sec),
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
                "channel": "StateVerge Public Domain Classic",
            }
            print(json.dumps(payload, indent=2, ensure_ascii=False))
            shutil.rmtree(pkg, ignore_errors=True)
        elif res.status == "dry_run":
            print("OK: dry-run complete (no upload).")
        return 0

    err_payload = {"ok": False, "status": res.status, "error": res.error}
    print(json.dumps(err_payload, indent=2, ensure_ascii=False), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
