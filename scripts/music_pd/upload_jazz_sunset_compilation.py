#!/usr/bin/env python3
"""Upload Jazz Sunset compilation to StateVerge Public Domain Classic.

Run with repo venv:
  .venv-youtube/bin/python3 scripts/music_pd/upload_jazz_sunset_compilation.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "nyc_auto"))

from youtube_token_paths import resolve_client_secrets, resolve_pd_classic_upload_token
from youtube_upload import upload_from_package_directory

VIDEO = Path.home() / "Desktop" / "SV_output" / "Jazz_Sunset_Manhattan.mp4"
THUMB = Path.home() / "Desktop" / "SV_output" / "Jazz_Sunset_Manhattan_thumbnail.jpg"
META = REPO / "scripts" / "music_pd" / "jazz_sunset_compilation_youtube_metadata.txt"
THUMB_SCRIPT = REPO / "scripts" / "music_pd" / "make_jazz_sunset_thumbnail.sh"
STAGING = REPO / "data" / "youtube_pd_classic_direct_upload_staging"

TITLE = "Manhattan Sunset Jazz | 1 Hour 23 Min | Vintage Instrumentals | NYC 4K"
TAGS = (
    "vintage jazz,jazz playlist,manhattan sunset,nyc jazz,study music,work music,"
    "instrumental jazz,public domain jazz,lo-fi jazz,relaxing jazz,jazz mix,"
    "1 hour jazz,long jazz mix,background music,nyc ambience,golden hour,"
    "stateverge,public domain classic,jazz standards,ragtime,dixieland jazz,"
    "cafe music,reading music,focus music,4k nyc"
)


def load_description() -> str:
    text = META.read_text(encoding="utf-8")
    start = text.index("=== DESCRIPTION ===") + len("=== DESCRIPTION ===")
    end = text.index("=== TAGS")
    return text[start:end].strip()


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--privacy", default="unlisted", choices=("private", "unlisted", "public"))
    ap.add_argument("--allow-public", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--skip-thumbnail", action="store_true")
    args = ap.parse_args()

    if not VIDEO.is_file():
        print(f"Missing video: {VIDEO}", file=sys.stderr)
        return 2

    if not args.skip_thumbnail:
        subprocess.run(["bash", str(THUMB_SCRIPT)], check=True)

    desc = load_description()
    token_path, _ = resolve_pd_classic_upload_token(None)
    sec = resolve_client_secrets(None)

    STAGING.mkdir(parents=True, exist_ok=True)
    pkg = STAGING / f"jazz_sunset_{uuid.uuid4().hex[:10]}"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "selected_video_path.txt").write_text(str(VIDEO) + "\n", encoding="utf-8")
    (pkg / "description.txt").write_text(desc + "\n", encoding="utf-8")
    (pkg / "tags.txt").write_text(TAGS + "\n", encoding="utf-8")
    if THUMB.is_file():
        shutil.copy2(THUMB, pkg / "thumbnail_text.jpg")

    res = upload_from_package_directory(
        pkg,
        privacy=args.privacy,
        allow_public=args.allow_public,
        title=TITLE,
        description=desc,
        tags_str=TAGS,
        category_id="10",
        dry_run=args.dry_run,
        token_path=token_path,
        client_secrets=sec,
        token_path_used=str(token_path),
        client_secrets_path_used=str(sec),
        review_queue=False,
    )

    if res.ok and res.status == "success" and res.video_id:
        payload = {
            "ok": True,
            "video_id": res.video_id,
            "url": f"https://www.youtube.com/watch?v={res.video_id}",
            "title": res.title,
            "privacy": res.privacy,
        }
        out = VIDEO.parent / "jazz_sunset_upload_result.json"
        out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(payload, indent=2))
        shutil.rmtree(pkg, ignore_errors=True)
        return 0

    if res.ok and res.status == "dry_run":
        print("OK: dry-run complete")
        return 0

    print(json.dumps({"ok": False, "status": res.status, "error": res.error}, indent=2), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
