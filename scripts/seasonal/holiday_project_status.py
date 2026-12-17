#!/usr/bin/env python3
"""Print completion status for the StateVerge holiday albums project."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from agents.holiday_albums.spec import load_config

INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
RENDER_ROOT = Path("/Volumes/SV_CACHE/renders/stateverge_holiday_mvs_v1")
CATALOG = REPO / "data/music_library/en_v2/albums_en.json"
HOLIDAY_INDEX = REPO / "data/music_library/holidays/manifest.json"
LIGHT_EN_CATS = {
    "christmas_orchestral", "christmas_gospel_pop", "christmas_piano_ambient",
    "christmas_rnb_soul", "christmas_worship_contemporary", "christmas_hymn_reimagined",
    "christmas_sleep_ambient", "christmas_lofi_city",
}


def main() -> int:
    cfg = load_config()
    catalog = json.loads(CATALOG.read_text()) if CATALOG.is_file() else {"albums": []}
    cat_slugs = {a.get("category") for a in catalog.get("albums", [])}

    total_target = 0
    total_audio = 0
    total_full = 0
    total_catalog = 0
    rows = []

    for hk in cfg.holiday_keys():
        img_dir = RENDER_ROOT / hk / "_images"
        img_n = len([p for p in img_dir.glob("*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}]) if img_dir.is_dir() else 0
        for vk in cfg.variant_keys(hk):
            v = cfg.get_variant(hk, vk)
            mp3s = sorted((INBOX / v.slug).glob("*.mp3")) if (INBOX / v.slug).is_dir() else []
            n = len(mp3s)
            total_target += 24
            total_audio += n
            mp4 = RENDER_ROOT / hk / v.slug / f"{v.slug}.mp4"
            has_full = mp4.is_file()
            if has_full:
                total_full += 1
            in_cat = v.slug in cat_slugs
            if in_cat:
                total_catalog += 1
            rows.append((hk, v.slug, n, has_full, in_cat, img_n))

    light_en_audio = sum(
        len(list((INBOX / c).glob("*.mp3"))) for c in LIGHT_EN_CATS if (INBOX / c).is_dir()
    )
    light_en_cat = sum(1 for c in LIGHT_EN_CATS if c in cat_slugs)

    print("=== StateVerge Holiday Project Status ===\n")
    print(f"Main pipeline (11 holidays × 3 variants × 24 songs = 792 target)")
    print(f"  audio:   {total_audio}/{total_target} ({100*total_audio/max(total_target,1):.1f}%)")
    print(f"  full MV: {total_full}/33")
    print(f"  catalog: {total_catalog}/33 variant albums")
    print(f"\nChristmas Light EN pilot (8 × 3 = 24)")
    print(f"  audio:   {light_en_audio}/24")
    print(f"  catalog: {light_en_cat}/8")
    if HOLIDAY_INDEX.is_file():
        idx = json.loads(HOLIDAY_INDEX.read_text())
        s = idx.get("summary") or {}
        print(f"\nHoliday library index: {HOLIDAY_INDEX.name}")
        print(f"  catalog tracks indexed: {s.get('catalog_tracks', '?')}")
        print(f"  generated_at: {idx.get('generated_at', '?')}")
    print(f"\nPer variant:")
    cur = ""
    for hk, slug, n, full, cat, img_n in rows:
        if hk != cur:
            print(f"\n  [{hk}] images {img_n}/5")
            cur = hk
        flags = []
        if n >= 24:
            flags.append("audio✓")
        elif n:
            flags.append(f"audio={n}")
        else:
            flags.append("audio✗")
        flags.append("mv✓" if full else "mv✗")
        flags.append("cat✓" if cat else "cat✗")
        print(f"    {slug}: {' '.join(flags)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
