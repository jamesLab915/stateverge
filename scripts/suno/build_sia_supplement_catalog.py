#!/usr/bin/env python3
"""Build Sia-style EN supplement Suno catalog (4 风格 albums x 10 distinct songs).

Sia-INSPIRED mood/production (original StateVerge sound, no artist imitation in the
prompt text). Lyrics stay hymn/faith-rooted and fully differentiated via
build_unique_lyrics. Each album forces its sia_* style influence + a per-style
production twist. Also registers the 40 titles into the emotion taxonomy so the
titling / playlist / compilation pipelines pick them up.

Output catalog -> stateverge_sia_supplement_catalog.json
  consumed by suno_batch_auto.py (generation) and music_en/build_albums_en.py (ingest).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from lyrics_differentiation import build_unique_lyrics, validate_catalog
from stateverge_radio_styles import build_style_line, load_brand

from sia_supplement_themes import SIA_ALBUMS, SIA_SLOT_OFFSET, THEMES

SCRIPT_DIR = Path(__file__).parent
REPO = SCRIPT_DIR.parents[1]
OUT = SCRIPT_DIR / "stateverge_sia_supplement_catalog.json"
TAXONOMY = REPO / "config" / "stateverge_light_emotion_taxonomy.json"
SUPP_ROOT = Path("/Volumes/SV_BACKUP/suno/stateverge_vocal_v2")  # same root, new category folders

# Sia anthems run hotter than the gentle-companion base; per-influence BPM windows.
BPM_WINDOW = {
    "sia_anthem": (88, 112),
    "sia_breakthrough": (84, 108),
    "sia_stripped": (62, 76),
    "sia_electro_calm": (76, 92),
}

# Per-style production twists (rotated per slot for in-album variety).
TWISTS = {
    "sia_anthem": [
        "intimate hush in the verse exploding into a powerful belted chorus, {bpm} BPM, big anthemic drums on the hook",
        "piano-driven build rising to a soaring full-voiced chorus, {bpm} BPM, cinematic pop swell",
        "vulnerable low verse opening into a wide dynamic chorus, {bpm} BPM, modern anthemic pop production",
    ],
    "sia_breakthrough": [
        "pulsing synth heartbeat under a breathy verse, huge freeing chorus, {bpm} BPM, bright uplifting release",
        "atmospheric pad with a four-on-the-floor lift into a soaring open chorus, {bpm} BPM",
        "downtempo verse opening into an anthemic major-key drop, {bpm} BPM, euphoric resolve",
    ],
    "sia_stripped": [
        "solo piano and close vocal swelling into one cathartic powerful release, {bpm} BPM",
        "minimal piano with a soft pad, raw emotive build, {bpm} BPM, intimate and tender",
        "sparse piano ballad, trembling verse rising to a full-hearted bridge, {bpm} BPM",
    ],
    "sia_electro_calm": [
        "soft pulsing synth and gentle beat, fragile verse into a reassuring chorus, {bpm} BPM, dreamy reverb space",
        "downtempo electro bed, breathy intimate vocal, calm anthemic lift, {bpm} BPM",
        "ambient synth-pop with a slow heartbeat pulse, soothing resolve, {bpm} BPM",
    ],
}

VOCAL_AUG = (
    "with a powerful emotive delivery, vulnerable breathy verses and a soaring "
    "expressive chorus, wide dynamic range, sincere not theatrical"
)

# Sia-friendly vocal rules (replaces the gentle base rule that forbids dynamics).
SIA_VOCAL_RULES = (
    "memorable pop chorus hook, emotive and dynamic with a soulful expressive belt, "
    "suitable for long listening, no preaching tone"
)


def _bpm(influence: str, slot: int) -> int:
    lo, hi = BPM_WINDOW.get(influence, (78, 96))
    return lo + (slot * 4) % (hi - lo + 1)


def build_sia_prompt(album: dict, brand: dict, *, slot: int) -> str:
    voice_desc = brand["voices"][album["voice"]]["description"].replace(
        "intimate and peaceful, never dramatic or preachy",
        "expressive and dynamic, sincere not preachy",
    )
    scene = brand["scene_variants"][album["scene"]]["scene"]
    influence_tags = brand["style_influences"][album["influence"]]["tags"]
    prod = brand["production_base"]
    foundation = brand["creative_foundation"]["prompt_clause"]
    diff = str(brand.get("lyrics_differentiation", {}).get("prompt_clause") or "").strip()
    bpm = _bpm(album["influence"], slot)
    twist_pool = TWISTS[album["influence"]]
    twist = twist_pool[slot % len(twist_pool)].format(bpm=bpm)
    parts = [
        voice_desc,
        VOCAL_AUG,
        "StateVerge Radio companion song",
        foundation,
        scene,
        influence_tags,
        twist,
        prod["instruments"],
        SIA_VOCAL_RULES,
        "English lyrics",
    ]
    if diff:
        parts.append(diff)
    return ", ".join(parts)


def build_variants(album: dict, brand: dict, *, slot_start: int) -> list[dict]:
    songs = THEMES[album["category"]]
    variants: list[dict] = []
    for i, (song_title, verses) in enumerate(songs):
        slot = slot_start + i
        variants.append(
            {
                "title": song_title,  # no " — " so ingest keeps the full distinct title
                "prompt": build_sia_prompt(album, brand, slot=slot),
                "style": build_style_line(album["voice"], album["influence"], brand),
                "lyrics": build_unique_lyrics(verses, slot),
            }
        )
    return variants


def build_entries(brand: dict) -> list[dict]:
    entries: list[dict] = []
    slot = SIA_SLOT_OFFSET
    for album in SIA_ALBUMS:
        variants = build_variants(album, brand, slot_start=slot)
        entries.append(
            {
                "category": album["category"],
                "style": variants[0]["style"],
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
                "batch_version": "sia_supp_v1",
                "lyric_slot_offset": SIA_SLOT_OFFSET,
            }
        )
        slot += len(variants)
    return entries


def register_taxonomy() -> None:
    tax = json.loads(TAXONOMY.read_text(encoding="utf-8"))
    emotions = tax["emotions"]
    songs = tax["songs"]
    added = 0
    skipped = 0
    for album in SIA_ALBUMS:
        emo = album["emotion"]
        generic = str(emotions[emo].get("generic_title") or '🙏 "{song}"')
        for title, verses in THEMES[album["category"]]:
            if title in songs:
                skipped += 1
                continue
            songs[title] = {
                "primary": emo,
                "secondary": [],
                "emotion_title": generic.replace("{song}", title),
                "lyric_seed": ", ".join(verses[:2]),
            }
            added += 1
    TAXONOMY.write_text(json.dumps(tax, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"taxonomy: +{added} sia songs registered ({skipped} already present)")


def main() -> None:
    brand = load_brand()
    entries = build_entries(brand)

    errors = validate_catalog(entries)
    if errors:
        print("Lyrics differentiation FAILED:", file=sys.stderr)
        for e in errors[:30]:
            print(f"  - {e}", file=sys.stderr)
        raise SystemExit(1)

    SUPP_ROOT.mkdir(parents=True, exist_ok=True)
    for album in SIA_ALBUMS:
        (SUPP_ROOT / str(album["category"])).mkdir(parents=True, exist_ok=True)

    OUT.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    total = sum(len(e["prompt_variants"]) for e in entries)
    print(f"Sia supplement: {len(entries)} albums, {total} new songs")
    for e in entries:
        print(f"  {e['category']}: {len(e['prompt_variants'])} → target {e['target']}")

    register_taxonomy()
    print(f"Catalog → {OUT}")
    print(f"Audio root → {SUPP_ROOT}")


if __name__ == "__main__":
    main()
