#!/usr/bin/env python3
"""Remove duplicate / invalid Suno inbox files and inflated catalog entries.

Deletes all MP3 from known failed holiday batch categories, partial render work
dirs, and strips matching albums from albums_en.json.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from agents.holiday_albums.spec import load_config

INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
RENDER = Path("/Volumes/SV_CACHE/renders/stateverge_holiday_mvs_v1")
CATALOG = REPO / "data/music_library/en_v2/albums_en.json"
ARCHIVE = REPO / "data/suno_cleanup_archive"
LIGHT_EN = {
    "christmas_orchestral", "christmas_gospel_pop", "christmas_piano_ambient",
    "christmas_rnb_soul", "christmas_worship_contemporary", "christmas_hymn_reimagined",
    "christmas_sleep_ambient", "christmas_lofi_city",
}


def md5_file(p: Path) -> str:
    h = hashlib.md5()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    cfg = load_config()
    variant_slugs = {v.slug for v in cfg.all_variants()}
    wipe_cats = variant_slugs | LIGHT_EN

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    manifest: dict = {"timestamp": ts, "deleted_files": [], "deleted_dirs": [], "catalog_removed": []}
    ARCHIVE.mkdir(parents=True, exist_ok=True)

    # 1) Delete inbox mp3 in holiday categories
    for cat in sorted(wipe_cats):
        d = INBOX / cat
        if not d.is_dir():
            continue
        for mp3 in sorted(d.glob("*.mp3")):
            manifest["deleted_files"].append(str(mp3))
            mp3.unlink(missing_ok=True)

    # 2) Delete any numbered mp3 directly under inbox root (misplaced)
    for mp3 in INBOX.glob("*_*.mp3"):
        if mp3.is_file():
            manifest["deleted_files"].append(str(mp3))
            mp3.unlink(missing_ok=True)

    # 3) Clear partial render work dirs (keep thumbs/images)
    for hk in cfg.holiday_keys():
        for vk in cfg.variant_keys(hk):
            v = cfg.get_variant(hk, vk)
            mdir = RENDER / hk / v.slug
            work = mdir / "work"
            for name in (f"{v.slug}.mp4", f"{v.slug}_sample.mp4"):
                p = mdir / name
                if p.is_file():
                    manifest["deleted_files"].append(str(p))
                    p.unlink(missing_ok=True)
            if work.is_dir():
                manifest["deleted_dirs"].append(str(work))
                shutil.rmtree(work, ignore_errors=True)

    # 4) Strip catalog holiday entries
    if CATALOG.is_file():
        backup = CATALOG.with_suffix(f".json.pre_cleanup_{ts}.bak")
        shutil.copy(CATALOG, backup)
        catalog = json.loads(CATALOG.read_text())
        kept = []
        for a in catalog.get("albums", []):
            cat = a.get("category", "")
            if cat in wipe_cats:
                manifest["catalog_removed"].append(cat)
            else:
                kept.append(a)
        catalog["albums"] = kept
        catalog["total_songs"] = sum(len(a.get("tracks", [])) for a in kept)
        CATALOG.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n")
        manifest["catalog_backup"] = str(backup)
        manifest["total_songs_after"] = catalog["total_songs"]

    out = ARCHIVE / f"cleanup_{ts}.json"
    out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")

    print(f"deleted mp3: {len(manifest['deleted_files'])}")
    print(f"removed catalog albums: {len(manifest['catalog_removed'])}")
    print(f"catalog total_songs now: {manifest.get('total_songs_after', '?')}")
    print(f"manifest: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
