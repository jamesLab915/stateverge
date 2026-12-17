#!/usr/bin/env python3
"""Build gothic worship EN supplement catalog.

Default run plan (user request):
  - each round: submit/download 20 songs
  - loop 20 rounds → target 400

Rotates the 8 base gothic prompts across all slots.
Simple-mode prompts (no Custom lyrics) — more reliable Create button.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from gothic_worship_themes import GOTHIC_ALBUMS, GOTHIC_SLOT_OFFSET, SONGS

SCRIPT_DIR = Path(__file__).parent
REPO = SCRIPT_DIR.parents[1]
OUT = SCRIPT_DIR / "stateverge_gothic_worship_supplement_catalog.json"
TAXONOMY = REPO / "config" / "stateverge_light_emotion_taxonomy.json"
AUDIO_ROOT = Path("/Volumes/SV_BACKUP/suno/stateverge_vocal_v2")

# 一次性生成 20 首并下载，循环 20 次
BATCH_SIZE = 20
ROUNDS = 20
TARGET = BATCH_SIZE * ROUNDS  # 400

STYLE = (
    "gothic worship, cathedral reverb, industrial percussion, gospel choir, "
    "cinematic dark hymn, English lyrics, original StateVerge sound"
)


def build_entries() -> list[dict]:
    album = GOTHIC_ALBUMS[0]
    variants: list[dict] = []
    for i in range(TARGET):
        base_title, _emo, prompt, _verses = SONGS[i % len(SONGS)]
        short = base_title.split(" (")[0].strip()
        # Unique display title per slot for ingest / taxonomy
        title = f"{short} · {i + 1:03d}"
        # Light prompt diversifier so Suno doesn't collapse clones
        twist = (
            f"variation {i + 1} of {TARGET}, unique melody and arrangement, "
            f"distinct chorus hook, do not reuse prior StateVerge hooks"
        )
        variants.append(
            {
                "title": title,
                "prompt": f"{prompt}, {twist}",
                "style": STYLE,
            }
        )
    entry = {
        "category": album["category"],
        "title": album["album_title"],
        "style": STYLE,
        "prompt": variants[0]["prompt"],
        "no_vocals": False,
        "skip_lyrics_check": True,
        "n_songs": 1,
        "wait_sec": 600,
        "target": TARGET,
        "chunk_size": BATCH_SIZE,
        "submit_gap": 12,
        "batch_delay": 60,
        "prompt_variants": variants,
        "batch_version": "gothic_worship_v2_20x20",
        "lyric_slot_offset": GOTHIC_SLOT_OFFSET,
    }
    return [entry]


def register_taxonomy() -> None:
    """Register the 8 base titles (not all 400 numbered variants)."""
    tax = json.loads(TAXONOMY.read_text(encoding="utf-8"))
    emotions = tax["emotions"]
    songs = tax["songs"]
    added = 0
    skipped = 0
    for title, emo, _prompt, verses in SONGS:
        short = title.split(" (")[0].strip()
        if short in songs or title in songs:
            skipped += 1
            continue
        generic = str(emotions[emo].get("generic_title") or '🙏 "{song}"')
        songs[short] = {
            "primary": emo,
            "secondary": [],
            "emotion_title": generic.replace("{song}", short),
            "lyric_seed": ", ".join(verses[:2]),
        }
        added += 1
    TAXONOMY.write_text(json.dumps(tax, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"taxonomy: +{added} gothic songs registered ({skipped} already present)")


def main() -> None:
    entries = build_entries()
    cat = GOTHIC_ALBUMS[0]["category"]
    (AUDIO_ROOT / cat).mkdir(parents=True, exist_ok=True)

    OUT.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    e = entries[0]
    print(
        f"Gothic worship: target {e['target']} "
        f"({ROUNDS} rounds × {BATCH_SIZE}/round), "
        f"{len(e['prompt_variants'])} variants"
    )
    print(f"  chunk_size={e['chunk_size']} wait_sec={e['wait_sec']} submit_gap={e['submit_gap']}")
    register_taxonomy()
    print(f"Catalog → {OUT}")
    print(f"Audio root → {AUDIO_ROOT / cat}")


if __name__ == "__main__":
    main()
