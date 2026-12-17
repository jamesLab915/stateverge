#!/usr/bin/env python3
"""
Organize downloaded Suno holiday songs into holiday/variant folders,
then deduplicate by file size (exact audio duplicates).

Input:  /Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/{variant_slug}/
Output: /Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/{holiday}/{variant_slug}/

Holiday mapping:
  christmas   → christmas_a_orchestral, christmas_b_gospel_pop, christmas_c_solo_piano_ambient
  thanksgiving → thanksgiving_a_*, thanksgiving_b_*, thanksgiving_c_*
  new_year    → new_year_a_*, new_year_b_*, new_year_c_*
  valentines  → valentines_a_*, valentines_b_*, valentines_c_*
  easter      → easter_a_*, easter_b_*
  halloween   → halloween_a_*
  summer      → summer_a_*, summer_b_*, summer_c_*
  autumn      → autumn_a_*, autumn_b_*, autumn_c_*
  independence_day → independence_day_a_*
  winter      → winter_a_*, winter_b_*, winter_c_*
"""
from __future__ import annotations

import hashlib
import shutil
from collections import defaultdict
from pathlib import Path

INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".aac"}

HOLIDAY_MAP = {
    "christmas": ["christmas_a_orchestral", "christmas_b_gospel_pop", "christmas_c_solo_piano_ambient"],
    "thanksgiving": ["thanksgiving_a_americana_folk", "thanksgiving_b_soul_gospel", "thanksgiving_c_meditative_piano"],
    "new_year": ["new_year_a_epic_cinematic", "new_year_b_reflective_acoustic", "new_year_c_electronic_atmospheric"],
    "valentines": ["valentines_a_late_night_jazz", "valentines_b_contemporary_pop_ballad", "valentines_c_rb_soul"],
    "easter": ["easter_a_sacred_choral", "easter_b_indie_folk_spring"],
    "halloween": ["halloween_a_cinematic_horror_orchestral"],
    "summer": ["summer_a_tropical_pop", "summer_b_chillwave_lo_fi", "summer_c_worship_outdoor"],
    "autumn": ["autumn_a_cinematic_piano_strings"],
    "independence_day": ["independence_day_a_patriotic_orchestral"],
    "winter": ["winter_a_orchestral_snowscape"],
}

# Build reverse map: variant_slug → holiday
SLUG_TO_HOLIDAY: dict[str, str] = {}
for holiday, slugs in HOLIDAY_MAP.items():
    for slug in slugs:
        SLUG_TO_HOLIDAY[slug] = holiday


def file_hash(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def collect_audio(folder: Path) -> list[Path]:
    return sorted(
        f for f in folder.rglob("*")
        if f.is_file() and f.suffix.lower() in AUDIO_EXTS and not f.name.startswith("._")
    )


def organize():
    print("\n=== Step 1: Move variant folders into holiday subfolders ===\n")

    for slug, holiday in SLUG_TO_HOLIDAY.items():
        src = INBOX / slug
        if not src.exists():
            continue
        dest_parent = INBOX / holiday
        dest = dest_parent / slug
        if src == dest:
            continue
        dest_parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            # Merge: move files from src into dest
            for f in collect_audio(src):
                target = dest / f.name
                if not target.exists():
                    shutil.move(str(f), str(target))
                    print(f"  merged {f.name} → {holiday}/{slug}/")
            # Remove empty src
            try:
                src.rmdir()
            except OSError:
                pass
        else:
            shutil.move(str(src), str(dest))
            print(f"  {slug}/ → {holiday}/{slug}/")

    print("\n=== Step 2: Deduplicate by MD5 hash within each variant folder ===\n")

    total_removed = 0
    for holiday in HOLIDAY_MAP:
        h_dir = INBOX / holiday
        if not h_dir.exists():
            continue
        for slug_dir in sorted(h_dir.iterdir()):
            if not slug_dir.is_dir():
                continue
            files = collect_audio(slug_dir)
            if not files:
                continue

            seen: dict[str, Path] = {}
            dupes = []
            for f in files:
                h = file_hash(f)
                if h in seen:
                    dupes.append(f)
                else:
                    seen[h] = f

            if dupes:
                print(f"  {slug_dir.name}: {len(dupes)} duplicate(s) removed")
                for d in dupes:
                    d.unlink()
                    total_removed += 1
            else:
                print(f"  {slug_dir.name}: no duplicates ({len(files)} files)")

    print(f"\n  Total duplicates removed: {total_removed}")

    print("\n=== Step 3: Final count ===\n")
    grand_total = 0
    for holiday in sorted(HOLIDAY_MAP):
        h_dir = INBOX / holiday
        if not h_dir.exists():
            print(f"  {holiday}: (no folder)")
            continue
        holiday_total = 0
        for slug_dir in sorted(h_dir.iterdir()):
            if not slug_dir.is_dir():
                continue
            n = len(collect_audio(slug_dir))
            holiday_total += n
            print(f"  {holiday}/{slug_dir.name}: {n} songs")
        print(f"    → {holiday} subtotal: {holiday_total}")
        grand_total += holiday_total
    print(f"\n  GRAND TOTAL: {grand_total} songs")

    # Also handle christmas which is already in holiday subfolders
    christmas_dir = INBOX / "christmas"
    if christmas_dir.exists():
        for sub in sorted(christmas_dir.iterdir()):
            if sub.is_dir():
                n = len(collect_audio(sub))
                print(f"  christmas/{sub.name}: {n} songs (already organized)")


if __name__ == "__main__":
    organize()
