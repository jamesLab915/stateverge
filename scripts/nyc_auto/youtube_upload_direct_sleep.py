#!/usr/bin/env python3
"""Upload one video to **Deep Focus Lab** (Relax & Sleep) via ``token_sleep.json``.

Independent relax/sleep line. Never use NYC / Music / PD-Classic tokens here.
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
if str(_SCRIPT_DIR.parent) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR.parent))

from shorts_upload_helpers import build_direct_upload_metadata, infer_video_type  # noqa: E402
from stateverge_paths import CODE_ROOT  # noqa: E402
from youtube_scopes import MUSIC_SCOPES  # noqa: E402
from youtube_token_paths import (  # noqa: E402
    resolve_client_secrets,
    resolve_sleep_upload_token,
)
from youtube_upload import upload_from_package_directory  # noqa: E402

STAGING_ROOT = CODE_ROOT / "data" / "youtube_sleep_direct_upload_staging"
PROFILE_PATH = CODE_ROOT / "config" / "stateverge_sleep_channel_profile.json"

DEFAULT_TAGS = (
    "relaxing music,sleep music,deep sleep,sleep piano,piano music,calm music,"
    "study music,focus music,deep focus,ambient music,meditation,stress relief,"
    "insomnia,sleeping music,relaxing piano,ocean waves,sleep music piano"
)


def _expected_channel_id() -> str:
    try:
        return str(json.loads(PROFILE_PATH.read_text(encoding="utf-8")).get("youtube_channel_id") or "").strip()
    except (OSError, json.JSONDecodeError):
        return ""


def _guard_channel(token_path: Path) -> str:
    """Return '' if the token's channel matches the Deep Focus Lab id, else an error string."""
    exp = _expected_channel_id()
    if not exp:
        return ""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build

        creds = Credentials.from_authorized_user_file(str(token_path), MUSIC_SCOPES)
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        items = (yt.channels().list(part="snippet", mine=True).execute().get("items") or [])
        if not items:
            return "no_channel_for_token"
        cid = str(items[0].get("id") or "")
        if cid != exp:
            title = str((items[0].get("snippet") or {}).get("title") or "")
            return f"token channel {cid} ({title!r}) != Deep Focus Lab {exp}"
    except Exception as exc:  # noqa: BLE001
        return f"guard_check_failed: {exc}"
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--description", default="")
    ap.add_argument("--tags", default=DEFAULT_TAGS)
    ap.add_argument("--thumbnail", type=Path, default=None)
    ap.add_argument("--privacy", choices=("private", "unlisted", "public"), default="unlisted")
    ap.add_argument("--allow-public", action="store_true")
    ap.add_argument("--token", type=Path, default=None)
    ap.add_argument("--client-secrets", type=Path, default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force-reupload", action="store_true")
    ap.add_argument("--publish-at", default="", help="ISO8601 UTC (e.g. 2026-06-22T13:00:00Z) to schedule publish.")
    args = ap.parse_args()
    if args.privacy == "public" and not args.allow_public:
        print("ERROR: public requires --allow-public.", file=sys.stderr)
        return 3

    video = args.video.expanduser().resolve()
    if not video.is_file():
        print(f"ERROR: not a file: {video}", file=sys.stderr)
        return 2

    if infer_video_type(video) == "short":
        print(
            "ERROR: vertical Short detected — use youtube_upload_direct_sleep_shorts.py "
            "(Deep Focus Lab Shorts must not go through the long-form sleep uploader).",
            file=sys.stderr,
        )
        return 6

    token_path, warns = resolve_sleep_upload_token(args.token)
    if not token_path.is_file():
        print(f"ERROR: token missing (run youtube_auth_sleep.py): {token_path}", file=sys.stderr)
        return 2
    tit = (args.title or "").strip() or video.stem
    desc = (args.description or "").strip()
    tags_line = (args.tags or "").strip()
    if not desc:
        desc = (
            f"{tit}\n\n"
            "Relax, sleep, study and focus with calm ambient music and cinematic visuals.\n"
            "No talking. Continuous, gentle and uninterrupted.\n\n"
            "#relaxingmusic #sleepmusic #studymusic #deepfocus #ambient"
        )
    meta = build_direct_upload_metadata(
        video=video,
        title=tit,
        description=desc,
        tags_line=tags_line,
        privacy=args.privacy,
        default_language="en",
    )
    guard = _guard_channel(token_path)
    if guard:
        print(f"ERROR: channel_guard: {guard}", file=sys.stderr)
        return 6
    sec = resolve_client_secrets(args.client_secrets)

    thumb = None
    if args.thumbnail:
        thumb = args.thumbnail.expanduser().resolve()
        if not thumb.is_file():
            print(f"WARN: thumbnail not found, skipping: {thumb}", file=sys.stderr)
            thumb = None
    if thumb is None:
        cand = video.with_suffix(".jpg")
        if cand.is_file():
            thumb = cand

    print("=== youtube_upload_direct_sleep (Deep Focus Lab) ===")
    print(f"video={video}")
    print(f"token_path_used={token_path}")
    print(f"thumbnail={thumb}")
    print(f"privacy={args.privacy}")
    for w in warns:
        print(f"WARNING: {w}")

    STAGING_ROOT.mkdir(parents=True, exist_ok=True)
    pkg = STAGING_ROOT / f"sleep_{uuid.uuid4().hex[:12]}"
    pkg.mkdir(parents=True, exist_ok=True)

    tit = meta["title"]
    desc = meta["description"]
    tags_line = ", ".join(meta.get("tags") or [])
    (pkg / "selected_video_path.txt").write_text(str(video) + "\n", encoding="utf-8")
    (pkg / "description.txt").write_text(desc, encoding="utf-8")
    if tags_line:
        (pkg / "tags.txt").write_text(tags_line, encoding="utf-8")
    if thumb is not None:
        shutil.copy2(thumb, pkg / "thumbnail_base.jpg")

    (pkg / "youtube_metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    res = upload_from_package_directory(
        pkg,
        privacy=args.privacy,
        allow_public=args.allow_public,
        title=tit,
        description=desc or None,
        tags_str=tags_line or None,
        category_id="10",
        thumbnail=thumb,
        dry_run=args.dry_run,
        token_path=token_path,
        client_secrets=sec,
        force_reupload=args.force_reupload,
        publish_at=args.publish_at,
        allow_test_assets=False,
        token_path_used=str(token_path),
        client_secrets_path_used=str(sec),
        channel_type="long",
    )

    if res.ok:
        if res.status == "success" and res.video_id:
            payload = {
                "ok": True,
                "video_id": res.video_id,
                "url": f"https://www.youtube.com/watch?v={res.video_id}",
                "title": res.title,
                "privacy": res.privacy,
                "channel": "Deep Focus Lab",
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
