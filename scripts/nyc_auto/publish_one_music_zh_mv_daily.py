#!/usr/bin/env python3
"""Make any still-unlisted StateVerge Music 国语 MVs public.

New uploads are public (config ``default_privacy``). This run clears whatever
is still unlisted or private in the ledger: oldest first, live status checked,
``made_public_at`` written back so a re-run skips videos already public.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
MUSIC_ZH_PROJECT_ROOT = Path("/Volumes/Stateverge/VIDEO_LIBRARY/sv_cache/stateverge_music_zh_channel_auto")

for p in (REPO / "scripts", REPO / "scripts" / "nyc_auto", MUSIC_ZH_PROJECT_ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from google.auth.transport.requests import Request  # noqa: E402
from google.oauth2.credentials import Credentials  # noqa: E402
from googleapiclient.discovery import build  # noqa: E402

from youtube_token_paths import resolve_music_zh_upload_token  # noqa: E402
from channel_guard import validate_music_zh_channel_token  # noqa: E402
from stateverge_music.ledger import list_entries, upsert_entry  # noqa: E402


def log(msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[publish_one_music_zh_mv] [{ts}] {msg}", flush=True)


def _youtube(token_path: Path):
    # Use the scopes saved in the token: the token was re-authorised with a different set than
    # MUSIC_SCOPES, and asking for MUSIC_SCOPES on refresh fails with invalid_scope.
    creds = Credentials.from_authorized_user_file(str(token_path))
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _eligible_backlog() -> list[dict[str, Any]]:
    rows = list_entries(state="uploaded")
    out = [
        r for r in rows
        if r.get("youtube_video_id")
        and str(r.get("privacy") or "") != "public"
        and not r.get("made_public_at")
        and not r.get("hold_publish")
    ]
    out.sort(key=lambda r: str(r.get("uploaded_at") or r.get("created_at") or ""))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true", help="Pick the candidate and print it, but don't call the API.")
    ap.add_argument("--token", type=Path, default=None)
    ns = ap.parse_args()

    token_path, warnings = resolve_music_zh_upload_token(ns.token)
    for w in warnings:
        log(f"WARN {w}")
    ok, reason = validate_music_zh_channel_token(token_path)
    if not ok:
        log(f"ABORT wrong token for this channel: {reason} (token={token_path})")
        return 2

    backlog = _eligible_backlog()
    log(f"backlog size (unlisted, not yet made public) = {len(backlog)}")
    if not backlog:
        log("nothing to publish today")
        return 0

    if ns.dry_run:
        entry = backlog[0]
        log(f"candidate: {entry['youtube_video_id']}  \"{entry.get('youtube_title')}\"  uploaded_at={entry.get('uploaded_at')}")
        log("--dry-run: stopping before any API call")
        return 0

    yt = _youtube(token_path)
    for entry in backlog:
        vid = entry["youtube_video_id"]
        title = entry.get("youtube_title") or entry.get("public_title") or "(untitled)"
        log(f"candidate: {vid}  \"{title}\"  uploaded_at={entry.get('uploaded_at')}")

        resp = yt.videos().list(part="status,snippet", id=vid).execute()
        items = resp.get("items") or []
        if not items:
            log(f"  {vid} not found on YouTube (deleted?); marking ledger to skip it next time, trying next candidate")
            upsert_entry(entry["audio_key"], {"made_public_at": "SKIPPED_NOT_FOUND"})
            continue

        status = items[0]["status"]
        if status.get("privacyStatus") == "public":
            log(f"  {vid} is already public on YouTube (ledger was stale); syncing ledger, trying next candidate")
            upsert_entry(entry["audio_key"], {"privacy": "public", "made_public_at": datetime.now(timezone.utc).isoformat()})
            continue

        status["privacyStatus"] = "public"
        status.pop("publishAt", None)
        yt.videos().update(part="status", body={"id": vid, "status": status}).execute()
        now = datetime.now(timezone.utc).isoformat()
        upsert_entry(entry["audio_key"], {"privacy": "public", "made_public_at": now})
        log(f"PUBLISHED {vid} \"{title}\" -> public")

    log("backlog pass finished")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
