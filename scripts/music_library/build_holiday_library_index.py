#!/usr/bin/env python3
"""Build data/music_library/holidays/manifest.json from config + inbox + catalog.

Summarizes the 11-holiday × 3-variant pipeline (792-song target) plus optional
Christmas Light EN pilot entries already in albums_en.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from agents.holiday_albums.spec import load_config
from scripts.music_library.catalog_utils import CATALOG, load_catalog, probe_duration_sec

INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
OUT = REPO / "data/music_library/holidays/manifest.json"
TARGET_TRACKS = 24

LIGHT_EN_CATEGORIES = {
    "christmas_orchestral", "christmas_gospel_pop", "christmas_piano_ambient",
    "christmas_rnb_soul", "christmas_worship_contemporary", "christmas_hymn_reimagined",
    "christmas_sleep_ambient", "christmas_lofi_city",
}


def _audio_stats(slug: str, *, probe: bool) -> dict:
    cdir = INBOX / slug
    mp3s = sorted(p for p in cdir.glob("*.mp3") if not p.name.startswith("._")) if cdir.is_dir() else []
    total_sec = 0.0
    durations: list[float] = []
    if probe:
        for mp3 in mp3s:
            d = probe_duration_sec(mp3)
            if d:
                durations.append(d)
                total_sec += d
    return {
        "audio_dir": str(cdir),
        "track_count": len(mp3s),
        "target_tracks": TARGET_TRACKS,
        "audio_ready": len(mp3s) >= TARGET_TRACKS,
        "total_duration_sec": round(total_sec, 1) if durations else None,
        "avg_duration_sec": round(total_sec / len(durations), 1) if durations else None,
    }


def _catalog_album(catalog: dict, category: str) -> dict | None:
    for album in catalog.get("albums") or []:
        if album.get("category") == category:
            return album
    return None


def build_manifest(*, probe: bool = False) -> dict:
    cfg = load_config()
    catalog = load_catalog() if CATALOG.is_file() else {"albums": []}
    cat_by_slug = {a.get("category"): a for a in catalog.get("albums") or []}

    holidays: list[dict] = []
    total_audio = 0
    total_target = 0
    total_catalog = 0
    total_catalog_tracks = 0

    for hk in cfg.holiday_keys():
        hcfg = (cfg.raw.get("holidays") or {}).get(hk) or {}
        variants: list[dict] = []
        for vk in cfg.variant_keys(hk):
            v = cfg.get_variant(hk, vk)
            audio = _audio_stats(v.slug, probe=probe)
            cat = _catalog_album(catalog, v.slug)
            in_catalog = cat is not None
            total_audio += audio["track_count"]
            total_target += TARGET_TRACKS
            if in_catalog:
                total_catalog += 1
                total_catalog_tracks += int(cat.get("track_count") or 0)
            variants.append({
                "variant_key": vk,
                "variant_name": v.name,
                "slug": v.slug,
                "album_title": v.thumbnail_title or v.name,
                "genre": v.genre,
                "mood": v.mood,
                "voice": v.voice,
                "instrumental_only": v.instrumental_only,
                "youtube_title": v.youtube_title,
                "tags": v.tags,
                **audio,
                "in_catalog": in_catalog,
                "catalog_track_count": int(cat.get("track_count") or 0) if cat else 0,
                "suno_manifest": str(REPO / "data/holiday_albums" / hk / f"{v.slug}.suno.json"),
            })
        holidays.append({
            "holiday_key": hk,
            "holiday_label": str(hcfg.get("label") or hk.title()),
            "emoji": hcfg.get("emoji") or "",
            "variant_count": len(variants),
            "audio_tracks": sum(v["track_count"] for v in variants),
            "audio_target": len(variants) * TARGET_TRACKS,
            "catalog_variants": sum(1 for v in variants if v["in_catalog"]),
            "variants": variants,
        })

    light_en: list[dict] = []
    for cat in sorted(LIGHT_EN_CATEGORIES):
        audio = _audio_stats(cat, probe=probe)
        calbum = _catalog_album(catalog, cat)
        light_en.append({
            "category": cat,
            "pipeline": "christmas_light_en",
            **audio,
            "in_catalog": calbum is not None,
            "album_title": (calbum or {}).get("album_title"),
            "catalog_track_count": int((calbum or {}).get("track_count") or 0),
        })

    return {
        "series_id": "stateverge_holiday_albums",
        "series_title": "StateVerge Music · Holiday Albums (2h MV pipeline)",
        "version": 1,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "config_json": str(REPO / "config/stateverge_holiday_albums_v1.json"),
        "catalog_json": str(CATALOG),
        "audio_inbox_root": str(INBOX),
        "target_tracks_per_variant": TARGET_TRACKS,
        "summary": {
            "holidays": len(holidays),
            "variants": sum(h["variant_count"] for h in holidays),
            "audio_tracks": total_audio,
            "audio_target": total_target,
            "audio_pct": round(100 * total_audio / max(total_target, 1), 1),
            "catalog_variants": total_catalog,
            "catalog_tracks": total_catalog_tracks,
            "light_en_categories": len(LIGHT_EN_CATEGORIES),
            "light_en_audio": sum(x["track_count"] for x in light_en),
            "light_en_in_catalog": sum(1 for x in light_en if x["in_catalog"]),
        },
        "holidays": holidays,
        "christmas_light_en": light_en,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--probe", action="store_true", help="ffprobe each mp3 for duration (slow)")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    manifest = build_manifest(probe=args.probe)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    s = manifest["summary"]
    print(f"wrote {args.out}")
    print(
        f"main pipeline: audio {s['audio_tracks']}/{s['audio_target']} ({s['audio_pct']}%)  "
        f"catalog {s['catalog_variants']}/{s['variants']} variants  "
        f"{s['catalog_tracks']} tracks indexed"
    )
    print(
        f"light-en pilot: audio {s['light_en_audio']}/24  "
        f"catalog {s['light_en_in_catalog']}/8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
