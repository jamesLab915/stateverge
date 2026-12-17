#!/usr/bin/env python3
"""Build EN supplement Suno catalog — new distinct songs for thin emotion buckets.

One generation album per emotion (see en_supplement_themes.SUPP_ALBUMS), each
song a unique title with slot-differentiated lyrics. Output catalog is consumed
by suno_batch_auto.py (browser generation) and music_en/build_albums_en.py (ingest).
"""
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

from en_supplement_themes import SUPP_ALBUMS, SUPP_SLOT_OFFSET, THEMES

SCRIPT_DIR = Path(__file__).parent
OUT = SCRIPT_DIR / "stateverge_en_supplement_catalog.json"
SUPP_ROOT = Path("/Volumes/SV_BACKUP/suno/stateverge_vocal_v2")  # same root, new category folders


def build_variants(album: dict, brand: dict, *, slot_start: int) -> list[dict]:
    songs = THEMES[album["emotion"]]
    scene = album["scene"]
    diff = brand.get("lyrics_differentiation", {})
    clause = str(diff.get("prompt_clause") or "").strip()
    variants: list[dict] = []
    for i, (song_title, verses) in enumerate(songs):
        slot = slot_start + i
        inf = influence_for_index(slot, scene, brand)
        lyrics = build_unique_lyrics(verses, slot)
        prompt = build_prompt(album["voice"], scene, index=slot, brand=brand)
        if clause:
            prompt = f"{prompt}, {clause}"
        variants.append(
            {
                "title": song_title,  # no " — " so ingest keeps the full distinct title
                "prompt": prompt,
                "style": build_style_line(album["voice"], inf, brand),
                "lyrics": lyrics,
            }
        )
    return variants


def main() -> None:
    brand = load_brand()
    entries: list[dict] = []
    slot = SUPP_SLOT_OFFSET
    for album in SUPP_ALBUMS:
        variants = build_variants(album, brand, slot_start=slot)
        inf0 = influence_for_index(slot, album["scene"], brand)
        entries.append(
            {
                "category": album["category"],
                "style": build_style_line(album["voice"], inf0, brand),
                "prompt": variants[0]["prompt"],
                "title": album["album_title"],
                "no_vocals": False,
                "n_songs": 2,
                "wait_sec": 900,
                "target": len(variants),
                "submissions_per_round": 5,
                "submit_gap": 8,
                "batch_delay": 120,
                "prompt_variants": variants,
                "batch_version": "supp_wave1",
                "lyric_slot_offset": SUPP_SLOT_OFFSET,
            }
        )
        slot += len(variants)

    errors = validate_catalog(entries)
    if errors:
        print("Lyrics differentiation FAILED:", file=sys.stderr)
        for e in errors[:30]:
            print(f"  - {e}", file=sys.stderr)
        raise SystemExit(1)

    SUPP_ROOT.mkdir(parents=True, exist_ok=True)
    for album in SUPP_ALBUMS:
        (SUPP_ROOT / str(album["category"])).mkdir(parents=True, exist_ok=True)

    OUT.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    total = sum(len(e["prompt_variants"]) for e in entries)
    print(f"EN supplement: {len(entries)} albums, {total} new songs")
    for e in entries:
        print(f"  {e['category']}: {len(e['prompt_variants'])} → target {e['target']}")
    print(f"Catalog → {OUT}")
    print(f"Audio root → {SUPP_ROOT}")


if __name__ == "__main__":
    main()
