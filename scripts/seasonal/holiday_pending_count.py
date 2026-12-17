#!/usr/bin/env python3
"""Print pending holiday variant count (variants with <24 mp3). Exit 0 if all done."""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from agents.holiday_albums.spec import load_config

INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
TARGET = 24


def pending_variants() -> tuple[int, int, int]:
    cfg = load_config()
    total = 0
    done = 0
    songs = 0
    for hk in cfg.holiday_keys():
        for vk in cfg.variant_keys(hk):
            slug = cfg.get_variant(hk, vk).slug
            n = len(list((INBOX / slug).glob("*.mp3"))) if (INBOX / slug).is_dir() else 0
            total += 1
            songs += n
            if n >= TARGET:
                done += 1
    return total - done, songs, total * TARGET


def main() -> int:
    pending, songs, target_songs = pending_variants()
    print(f"pending_variants={pending}")
    print(f"audio={songs}/{target_songs}")
    return 0 if pending == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
