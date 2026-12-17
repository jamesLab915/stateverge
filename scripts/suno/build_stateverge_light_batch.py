#!/usr/bin/env python3
"""Build StateVerge Light Suno batch — 10 styles × 20 songs = 200 distinct tracks."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from lyrics_differentiation import validate_catalog
from stateverge_light_lyrics import build_light_lyrics
from stateverge_light_variation import build_variant_brief, style_fingerprint

SCRIPT_DIR = Path(__file__).parent
OUT = SCRIPT_DIR / "stateverge_light_albums.json"
LIGHT_ROOT = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums/stateverge_light")

SLOT_OFFSET = 3000
SONGS_PER_ALBUM = 20
ALBUM_COUNT = 10
TOTAL_SONGS = ALBUM_COUNT * SONGS_PER_ALBUM

LIGHT_ALBUMS: list[dict] = [
    {"category": "sv_light_signature", "style_key": "signature", "title": "StateVerge Signature", "no_vocals": False},
    {"category": "sv_light_manhattan_night", "style_key": "manhattan_night", "title": "Manhattan Night Drive", "no_vocals": False},
    {"category": "sv_light_ocean_healing", "style_key": "ocean_healing", "title": "Ocean Healing", "no_vocals": False},
    {"category": "sv_light_faith_inspired", "style_key": "faith_inspired", "title": "Faith Inspired", "no_vocals": False},
    {"category": "sv_light_cinematic_power", "style_key": "cinematic_power", "title": "Cinematic Power Pop", "no_vocals": False},
    {"category": "sv_light_rainy_window", "style_key": "rainy_window", "title": "Rainy Window", "no_vocals": False},
    {"category": "sv_light_nyc_sunrise", "style_key": "nyc_sunrise", "title": "NYC Sunrise", "no_vocals": False},
    {"category": "sv_light_ferry_journey", "style_key": "ferry_journey", "title": "Ferry Journey", "no_vocals": False},
    {"category": "sv_light_city_lights_worship", "style_key": "city_lights_worship", "title": "City Lights Worship", "no_vocals": False},
    {"category": "sv_light_piano_instrumental", "style_key": "piano_instrumental", "title": "Quiet Piano Instrumental", "no_vocals": True},
]


def validate_variant_diversity(variants: list[dict], *, label: str) -> list[str]:
    errors: list[str] = []
    styles = [style_fingerprint(str(v.get("style") or "")) for v in variants]
    prompts = [" ".join(str(v.get("prompt") or "").lower().split()) for v in variants]
    if len(set(styles)) != len(styles):
        errors.append(f"{label}: duplicate style briefs within album")
    if len(set(prompts)) != len(prompts):
        errors.append(f"{label}: duplicate prompts within album")
    return errors


def build_variants(album: dict, *, album_index: int) -> list[dict]:
    style_key = str(album["style_key"])
    display = str(album["title"])
    instrumental = bool(album.get("no_vocals"))
    variants: list[dict] = []

    for i in range(SONGS_PER_ALBUM):
        global_slot = SLOT_OFFSET + album_index * SONGS_PER_ALBUM + i
        song_title, lyrics = build_light_lyrics(global_slot, style_key)
        style, prompt = build_variant_brief(
            style_key,
            global_slot,
            song_title,
            instrumental=instrumental,
        )
        variants.append(
            {
                "title": f"{display} — {song_title}",
                "prompt": prompt,
                "style": style,
                "lyrics": lyrics,
            }
        )
    return variants


def main() -> None:
    entries: list[dict] = []
    diversity_errors: list[str] = []

    for album_index, album in enumerate(LIGHT_ALBUMS):
        variants = build_variants(album, album_index=album_index)
        diversity_errors.extend(
            validate_variant_diversity(variants, label=str(album["category"]))
        )
        entries.append(
            {
                "category": album["category"],
                "style": variants[0]["style"],
                "prompt": variants[0]["prompt"],
                "title": album["title"],
                "no_vocals": bool(album.get("no_vocals")),
                "n_songs": 1,
                "wait_sec": 900,
                "target": SONGS_PER_ALBUM,
                "submissions_per_round": 5,
                "submit_gap": 8,
                "batch_delay": 120,
                "prompt_variants": variants,
                "batch_version": "stateverge_light_v2",
                "lyric_slot_offset": SLOT_OFFSET,
            }
        )

    errors = validate_catalog(entries) + diversity_errors
    if errors:
        print("Catalog validation FAILED:", file=sys.stderr)
        for err in errors[:40]:
            print(f"  - {err}", file=sys.stderr)
        raise SystemExit(1)

    LIGHT_ROOT.mkdir(parents=True, exist_ok=True)
    for album in LIGHT_ALBUMS:
        (LIGHT_ROOT / str(album["category"])).mkdir(parents=True, exist_ok=True)

    manifest = {
        "batch_version": "stateverge_light_v2",
        "differentiation": "per-track unique style, prompt, BPM, key, lyrics; n_songs=1",
        "total_songs": TOTAL_SONGS,
        "albums": ALBUM_COUNT,
        "songs_per_album": SONGS_PER_ALBUM,
        "root_dir": str(LIGHT_ROOT),
        "lyric_slot_offset": SLOT_OFFSET,
        "catalog_json": str(OUT),
        "album_categories": [a["category"] for a in LIGHT_ALBUMS],
    }
    (LIGHT_ROOT / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    OUT.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"StateVerge Light v2: {len(entries)} styles × {SONGS_PER_ALBUM} distinct variants "
        f"= {TOTAL_SONGS} songs (n_songs=1)"
    )
    print(f"Catalog → {OUT}")
    print(f"Audio root → {LIGHT_ROOT}")


if __name__ == "__main__":
    main()
