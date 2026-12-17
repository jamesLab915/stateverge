#!/usr/bin/env python3
"""Build the authoritative EN song-title manifest for MV production.

One stable lookup: "<album_folder>/<audio_file>" -> final public song title.
Generated from albums_en.json (the ingested source of truth: every track already
carries its correct title). The MV renderer consults this FIRST, so a song's
on-screen / YouTube name no longer depends on catalog-by-index resolution and the
"001" class of bugs cannot recur (a missing entry is detectable, never a number).

Re-run any time after albums_en.json changes (idempotent).
"""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ALBUMS = REPO / "data" / "music_library" / "en_v2" / "albums_en.json"
OUT = REPO / "config" / "stateverge_music_en_title_manifest.json"


def main() -> None:
    data = json.loads(ALBUMS.read_text(encoding="utf-8"))
    titles: dict[str, dict[str, str]] = {}
    for s in data.get("songs_flat") or []:
        category = str(s.get("category") or "")
        audio_file = str(s.get("audio_file") or Path(str(s.get("audio_path") or "")).name)
        title = str(s.get("title") or "").strip()
        if not category or not audio_file or not title:
            continue
        key = f"{category}/{audio_file}"
        titles[key] = {
            "title": title,
            "full_title": str(s.get("full_title") or title),
            "album_title": str(s.get("album_title") or ""),
            "category": category,
        }
    payload = {
        "version": "stateverge_music_en_title_manifest_v1",
        "generated_from": str(ALBUMS),
        "count": len(titles),
        "key_format": "<album_folder>/<audio_file>",
        "titles": titles,
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    # quick sanity: any title that is purely a number (should be none)
    bad = [k for k, v in titles.items() if v["title"].isdigit()]
    print(f"Wrote {len(titles)} titles → {OUT}")
    if bad:
        print(f"WARNING: {len(bad)} numeric titles still present: {bad[:10]}")
    else:
        print("OK: no numeric/code titles.")


if __name__ == "__main__":
    main()
