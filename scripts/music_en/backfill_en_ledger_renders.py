#!/usr/bin/env python3
"""Link existing *_final.mp4 renders to EN MV publish ledger entries."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PIPELINE = Path("/Volumes/SV_CACHE/stateverge_music_channel_auto")
RENDERS = Path("/Volumes/SV_CACHE/renders/stateverge_music_mvs_v2")
LEDGER = PIPELINE / "ledger" / "mv_publish_ledger.json"

sys.path.insert(0, str(PIPELINE))
from stateverge_music.artist import infer_artist_id, resolve_song_title  # noqa: E402
from stateverge_music.ledger import audio_fingerprint, get_entry, upsert_entry  # noqa: E402


def _slug(artist: str, song: str) -> str:
    raw = f"{artist}_{song}".lower()
    out = []
    for ch in raw:
        if ch.isalnum():
            out.append(ch)
        elif ch in "-_ ":
            out.append("_")
    slug = "".join(out).strip("_")
    while "__" in slug:
        slug = slug.replace("__", "_")
    return slug[:120] or "untitled"


def main() -> int:
    data = json.loads(LEDGER.read_text(encoding="utf-8"))
    entries = data.get("entries") or {}
    updated = 0
    for key, row in list(entries.items()):
        audio = Path(str(row.get("audio_path") or ""))
        if not audio.is_file():
            continue
        artist_id, _ = infer_artist_id(str(row.get("album_folder") or audio.parent.name))
        song, _ = resolve_song_title(str(row.get("album_folder") or audio.parent.name), audio.name)
        slug = _slug(artist_id, song)
        final = RENDERS / f"{slug}_final.mp4"
        if not final.is_file():
            continue
        if row.get("final_video") == str(final) and row.get("state") in ("finalized", "uploaded"):
            continue
        patch = {
            "final_video": str(final),
            "composed_video": str(RENDERS / f"{slug}_composed.mp4") if (RENDERS / f"{slug}_composed.mp4").is_file() else row.get("composed_video"),
            "subtitled_video": str(RENDERS / f"{slug}_subtitled.mp4") if (RENDERS / f"{slug}_subtitled.mp4").is_file() else row.get("subtitled_video"),
        }
        if row.get("state") not in ("uploaded",):
            patch["state"] = "finalized"
        upsert_entry(key, patch)
        updated += 1
        print(f"linked {song} → {final.name}")

    from stateverge_music.audio_scan import ready_to_upload_jobs, buffer_status

    print(f"Updated {updated} ledger entries")
    print(f"ready_to_upload: {len(ready_to_upload_jobs())}")
    print(buffer_status())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
