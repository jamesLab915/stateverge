#!/usr/bin/env python3
"""Register the StateVerge Light EN Christmas albums into albums_en.json.

Scans the 8 Suno inbox categories, builds one album entry per category, and
appends them to data/music_library/en_v2/albums_en.json (backing up first).

Idempotent: any previously-registered album with one of these 8 categories is
removed before re-adding, so re-running after more tracks land is safe.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from scripts.music_library.catalog_utils import (
    CATALOG,
    finalize_catalog,
    load_catalog,
    max_song_id,
    probe_duration_sec,
    save_catalog,
)

PROMPTS = REPO / "data/holiday_albums/christmas_light_en/christmas_light_en_suno_prompts.json"
INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")

SCENE_VOICE = {
    "christmas_orchestral": ("light_ahead", "James-SV"),
    "christmas_gospel_pop": ("healing_grace", "Fiona-SV"),
    "christmas_piano_ambient": ("still_waters", "INSTRUMENTAL"),
    "christmas_rnb_soul": ("city_night", "James-SV"),
    "christmas_worship_contemporary": ("healing_grace", "Fiona-SV"),
    "christmas_hymn_reimagined": ("still_waters", "Fiona-SV"),
    "christmas_sleep_ambient": ("still_waters", "INSTRUMENTAL"),
    "christmas_lofi_city": ("city_night", "James-SV"),
}
CATEGORY_ORDER = list(SCENE_VOICE.keys())

SCENE_LABEL = {
    "light_ahead": "Light Ahead",
    "healing_grace": "Healing Grace",
    "still_waters": "Still Waters",
    "city_night": "City Night",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true", help="ffprobe each mp3 for duration_sec")
    args = ap.parse_args()

    catalog = load_catalog()
    prompts = {e["category"]: e for e in json.loads(PROMPTS.read_text())}

    albums = catalog.get("albums", [])
    albums = [a for a in albums if a.get("category") not in SCENE_VOICE]
    next_id = max_song_id(albums) + 1

    new_albums = []
    summary = []
    for cat in CATEGORY_ORDER:
        cdir = INBOX / cat
        mp3s = sorted(p for p in cdir.glob("*.mp3") if not p.name.startswith("._")) if cdir.is_dir() else []
        if not mp3s:
            summary.append((cat, 0, "skipped (no mp3 on disk)"))
            continue
        meta = prompts.get(cat, {})
        album_title = meta.get("album_title") or cat
        lyrics = meta.get("lyrics") or ""
        scene, voice = SCENE_VOICE[cat]
        scene_label = SCENE_LABEL.get(scene, scene)
        instrumental = voice == "INSTRUMENTAL"
        tracks = []
        for i, mp3 in enumerate(mp3s, 1):
            song_id = f"en_v2_{next_id:04d}"
            next_id += 1
            title = f"Take {i}"
            track = {
                "song_id": song_id,
                "index": i,
                "title": title,
                "full_title": f"{album_title} — {title}",
                "audio_path": str(mp3),
                "audio_file": mp3.name,
                "lyrics": lyrics,
                "category": cat,
                "album_title": album_title,
                "scene": scene,
                "scene_label": scene_label,
                "voice": voice,
                "holiday_key": "christmas",
                "holiday_label": "Christmas",
                "pipeline": "christmas_light_en",
                "instrumental": instrumental,
            }
            if args.probe:
                dur = probe_duration_sec(mp3)
                if dur is not None:
                    track["duration_sec"] = dur
            tracks.append(track)
        new_albums.append({
            "category": cat,
            "album_title": album_title,
            "scene": scene,
            "scene_label": scene_label,
            "voice": voice,
            "track_count": len(tracks),
            "tracks": tracks,
            "holiday_key": "christmas",
            "holiday_label": "Christmas",
            "pipeline": "christmas_light_en",
            "instrumental_only": instrumental,
        })
        summary.append((cat, len(tracks), f"album='{album_title}' scene={scene} voice={voice}"))

    albums.extend(new_albums)
    catalog["albums"] = albums
    finalize_catalog(catalog)
    backup = save_catalog(catalog)

    print(f"backup  -> {backup}")
    print(f"catalog -> {CATALOG}")
    print(f"total_songs = {catalog['total_songs']}  (+{sum(n for _, n, _ in summary)} christmas tracks across {len(new_albums)} albums)\n")
    for cat, n, note in summary:
        print(f"  {cat:<32} {n} tracks  {note}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
