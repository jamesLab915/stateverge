#!/usr/bin/env python3
"""Build StateVerge Radio album prompts from brand variables."""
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

OUT = Path(__file__).parent / "stateverge_vocal_albums.json"

LYRIC_THEMES: list[tuple[str, list[str]]] = [
    (
        "When the Road Feels Long",
        [
            "When the road feels long",
            "You are not alone",
            "When the night is dark",
            "There is still a light ahead",
        ],
    ),
    (
        "Morning Mercies",
        [
            "Morning light breaks through the gray",
            "Mercies new for today",
            "Every step You walk beside me",
            "In Your grace I am free",
        ],
    ),
    (
        "Valley of Trust",
        [
            "Through the valley I will trust",
            "You are faithful, You are just",
            "Shadows fall but You remain",
            "Peace like a gentle rain",
        ],
    ),
    (
        "Anchor of Love",
        [
            "When the waves rise high above",
            "You are my anchor, You are love",
            "Steady heart in shifting sand",
            "Holding me with gentle hands",
        ],
    ),
    (
        "Strength for Today",
        [
            "I don't need to see the end",
            "Just the strength You always send",
            "One more breath, one more prayer",
            "Knowing You are always there",
        ],
    ),
    (
        "Peace in the Storm",
        [
            "Thunder rolls across the sky",
            "Still Your peace is drawing nigh",
            "Fear may knock but will not stay",
            "You light up the darkest way",
        ],
    ),
    (
        "Footsteps in the Dark",
        [
            "I can't see what's up ahead",
            "But I hear Your quiet tread",
            "Footsteps in the dark with me",
            "Leading on to victory",
        ],
    ),
    (
        "Rest in Grace",
        [
            "Weary soul, lay down your fear",
            "Grace is always drawing near",
            "Rest in love that will not fail",
            "Hope will rise, the dawn will sail",
        ],
    ),
    (
        "Courage for Tomorrow",
        [
            "Yesterday is in Your hands",
            "Tomorrow in Your perfect plans",
            "Courage for the road ahead",
            "By Your word I will be led",
        ],
    ),
    (
        "Every Season",
        [
            "Winter cold and summer sun",
            "Every season, You are One",
            "Faithful through the joy and pain",
            "In the loss and in the gain",
        ],
    ),
    (
        "Whisper of Hope",
        [
            "In the silence, soft and low",
            "A whisper tells me You still know",
            "Every tear and every prayer",
            "Hope is blooming everywhere",
        ],
    ),
    (
        "Not Forsaken",
        [
            "Lonely hours and empty rooms",
            "But Your presence always blooms",
            "I am never left behind",
            "Mercy gentle, ever kind",
        ],
    ),
    (
        "Rivers of Mercy",
        [
            "Rivers of mercy wash my soul",
            "Making broken places whole",
            "Gentle current, steady flow",
            "Teaching me the way to go",
        ],
    ),
    (
        "Anchor in the Waves",
        [
            "Ocean wide and winds that roar",
            "You are my anchor evermore",
            "Calm inside the rising tide",
            "Safe because You stay beside",
        ],
    ),
    (
        "Walk by Faith",
        [
            "I may not know the path I tread",
            "But I walk where You have led",
            "Faith is small but it will grow",
            "Every step You make me know",
        ],
    ),
    (
        "Shelter in the Rain",
        [
            "Rain falls down on empty streets",
            "Still Your shelter is complete",
            "Under wings that never fold",
            "Stories of Your love retold",
        ],
    ),
    (
        "Light on the Highway",
        [
            "City lights and open road",
            "Carrying a lighter load",
            "Every mile a quiet prayer",
            "Knowing You are everywhere",
        ],
    ),
    (
        "Quiet Confidence",
        [
            "Not with noise but quiet trust",
            "Knowing You are always just",
            "Confidence that does not shout",
            "Peace is what I'm sure about",
        ],
    ),
    (
        "Dawn Is Coming",
        [
            "Darkest hour before the dawn",
            "Night will fade and hope goes on",
            "Eyes fixed on the coming day",
            "Grace will light the weary way",
        ],
    ),
    (
        "Everlasting Arms",
        [
            "When my strength is almost gone",
            "You enfold me in Your arms",
            "Everlasting, safe and near",
            "Wiping every doubt and fear",
        ],
    ),
]


def build_variants(album: dict, brand: dict, *, album_index: int) -> list[dict]:
    scene = brand["scene_variants"][album["scene"]]
    title = scene["title"]
    variants = []
    for i, (song_title, verses) in enumerate(LYRIC_THEMES):
        global_slot = album_index * len(LYRIC_THEMES) + i
        inf = influence_for_index(global_slot, album["scene"], brand)
        lyrics = build_unique_lyrics(verses, global_slot)
        prompt = build_prompt(album["voice"], album["scene"], index=global_slot, brand=brand)
        diff = brand.get("lyrics_differentiation", {})
        clause = str(diff.get("prompt_clause") or "").strip()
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
    entries = []
    for album_index, album in enumerate(brand["albums"]):
        scene = brand["scene_variants"][album["scene"]]
        variants = build_variants(album, brand, album_index=album_index)
        inf0 = influence_for_index(0, album["scene"], brand)
        entries.append(
            {
                "category": album["category"],
                "style": build_style_line(album["voice"], inf0, brand),
                "prompt": variants[0]["prompt"],
                "title": scene["title"],
                "no_vocals": False,
                "n_songs": 2,
                "wait_sec": 900,
                "target": album.get("target", 20),
                "submissions_per_round": 5,
                "submit_gap": 8,
                "batch_delay": 120,
                "prompt_variants": variants,
            }
        )
    errors = validate_catalog(entries)
    if errors:
        print("Lyrics differentiation FAILED:", file=sys.stderr)
        for e in errors[:20]:
            print(f"  - {e}", file=sys.stderr)
        raise SystemExit(1)
    OUT.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"StateVerge Radio: {len(entries)} albums × {len(LYRIC_THEMES)} unique-lyric variants → {OUT}")


if __name__ == "__main__":
    main()
