#!/usr/bin/env python3
"""Build StateVerge v2 vocal batch — 100 unique-lyric songs in a fresh folder."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from lyrics_differentiation import build_unique_lyrics, validate_catalog
from stateverge_radio_styles import (
    build_prompt,
    build_style_line,
    influence_for_index,
    load_brand,
)

from build_stateverge_albums import LYRIC_THEMES

SCRIPT_DIR = Path(__file__).parent
OUT = SCRIPT_DIR / "stateverge_vocal_albums_v2.json"
V2_ROOT = Path("/Volumes/SV_BACKUP/suno/stateverge_vocal_v2")

# Offset lyric slots so v2 hooks never collide with the legacy v1 batch (slots 0–499+).
SLOT_OFFSET = 1000
SONGS_PER_ALBUM = 20
ALBUM_COUNT = 15
TOTAL_SONGS = ALBUM_COUNT * SONGS_PER_ALBUM

V2_ALBUMS: list[dict[str, str | int]] = [
    # Phase 1 — original 5 albums (100 songs)
    {"category": "james_sv_v2_grace_carries_you", "voice": "james_sv", "scene": "healing_grace"},
    {"category": "james_sv_v2_city_lights", "voice": "james_sv", "scene": "city_night"},
    {"category": "james_sv_v2_still_waters", "voice": "james_sv", "scene": "still_waters"},
    {"category": "fiona_sv_v2_grace_carries_you", "voice": "fiona_sv", "scene": "healing_grace"},
    {"category": "fiona_sv_v2_light_ahead", "voice": "fiona_sv", "scene": "light_ahead"},
    # Phase 2 — expansion 10 albums (+200 songs → 300 total)
    {"category": "james_sv_v2_harbor_light", "voice": "james_sv", "scene": "healing_grace"},
    {"category": "james_sv_v2_open_road", "voice": "james_sv", "scene": "light_ahead"},
    {"category": "james_sv_v2_midnight_prayer", "voice": "james_sv", "scene": "city_night"},
    {"category": "james_sv_v2_river_peace", "voice": "james_sv", "scene": "still_waters"},
    {"category": "james_sv_v2_dawn_embers", "voice": "james_sv", "scene": "city_night"},
    {"category": "fiona_sv_v2_harbor_light", "voice": "fiona_sv", "scene": "healing_grace"},
    {"category": "fiona_sv_v2_open_road", "voice": "fiona_sv", "scene": "light_ahead"},
    {"category": "fiona_sv_v2_midnight_prayer", "voice": "fiona_sv", "scene": "city_night"},
    {"category": "fiona_sv_v2_river_peace", "voice": "fiona_sv", "scene": "still_waters"},
    {"category": "fiona_sv_v2_dawn_embers", "voice": "fiona_sv", "scene": "light_ahead"},
]


def build_variants(album: dict, brand: dict, *, album_index: int) -> list[dict]:
    scene = brand["scene_variants"][album["scene"]]
    title = scene["title"]
    variants = []
    diff = brand.get("lyrics_differentiation", {})
    clause = str(diff.get("prompt_clause") or "").strip()
    for i, (song_title, verses) in enumerate(LYRIC_THEMES):
        global_slot = SLOT_OFFSET + album_index * len(LYRIC_THEMES) + i
        inf = influence_for_index(global_slot, album["scene"], brand)
        lyrics = build_unique_lyrics(verses, global_slot)
        prompt = build_prompt(album["voice"], album["scene"], index=global_slot, brand=brand)
        if clause:
            prompt = f"{prompt}, {clause}"
        variants.append(
            {
                "title": f"{title} — {song_title}",
                "prompt": prompt,
                "style": build_style_line(album["voice"], inf, brand),
                "lyrics": lyrics,
            }
        )
    return variants


def main() -> None:
    brand = load_brand()
    entries: list[dict] = []
    for album_index, album in enumerate(V2_ALBUMS):
        scene = brand["scene_variants"][album["scene"]]
        variants = build_variants(album, brand, album_index=album_index)
        inf0 = influence_for_index(SLOT_OFFSET + album_index * len(LYRIC_THEMES), album["scene"], brand)
        entries.append(
            {
                "category": album["category"],
                "style": build_style_line(album["voice"], inf0, brand),
                "prompt": variants[0]["prompt"],
                "title": scene["title"],
                "no_vocals": False,
                "n_songs": 2,
                "wait_sec": 900,
                "target": SONGS_PER_ALBUM,
                "submissions_per_round": 5,
                "submit_gap": 8,
                "batch_delay": 120,
                "prompt_variants": variants,
                "batch_version": "v2",
                "lyric_slot_offset": SLOT_OFFSET,
            }
        )

    errors = validate_catalog(entries)
    if errors:
        print("Lyrics differentiation FAILED:", file=sys.stderr)
        for e in errors[:30]:
            print(f"  - {e}", file=sys.stderr)
        raise SystemExit(1)

    V2_ROOT.mkdir(parents=True, exist_ok=True)
    for album in V2_ALBUMS:
        (V2_ROOT / str(album["category"])).mkdir(parents=True, exist_ok=True)

    manifest = {
        "batch_version": "v2",
        "total_songs": TOTAL_SONGS,
        "albums": len(V2_ALBUMS),
        "songs_per_album": SONGS_PER_ALBUM,
        "root_dir": str(V2_ROOT),
        "lyric_slot_offset": SLOT_OFFSET,
        "catalog_json": str(OUT),
        "album_categories": [a["category"] for a in V2_ALBUMS],
    }
    (V2_ROOT / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    OUT.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"StateVerge v2: {len(entries)} albums × {SONGS_PER_ALBUM} unique-lyric variants "
        f"= {TOTAL_SONGS} songs"
    )
    print(f"Catalog → {OUT}")
    print(f"Audio root → {V2_ROOT}")


if __name__ == "__main__":
    main()
