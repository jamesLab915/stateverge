#!/usr/bin/env python3
"""Register holiday album variants (2h pipeline) into albums_en.json.

Scans /Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/<variant_slug>/ for mp3s, reads song
metadata from data/holiday_albums/<holiday>/<slug>.suno.json, and upserts
album entries. Idempotent: re-run replaces prior entries for known slugs.

Also registers Christmas Light EN via register_christmas_light_en when
--include-light-en is passed (default).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from agents.holiday_albums.spec import Variant, load_config
from scripts.music_library.build_holiday_library_index import build_manifest
from scripts.music_library.catalog_utils import (
    CATALOG,
    finalize_catalog,
    load_catalog,
    max_song_id,
    probe_duration_sec,
    save_catalog,
)

HOLIDAY_INDEX = REPO / "data/music_library/holidays/manifest.json"

INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
DATA = REPO / "data/holiday_albums"

SCENE_LABEL = {
    "light_ahead": "Light Ahead",
    "healing_grace": "Healing Grace",
    "still_waters": "Still Waters",
    "city_night": "City Night",
}


def normalize_voice(raw: str) -> str:
    s = (raw or "").strip()
    if not s or s.upper() in {"INSTRUMENTAL ONLY", "INSTRUMENTAL", "NONE"}:
        return "INSTRUMENTAL"
    if "James-SV" in s:
        return "James-SV"
    if "Fiona-SV" in s:
        return "Fiona-SV"
    if "SATB" in s or "choir" in s.lower():
        return "Choir"
    return s.split("—")[0].split("-")[0].strip() or "INSTRUMENTAL"


def infer_scene(v: Variant) -> str:
    n = v.name.lower()
    m = (v.mood or "").lower()
    g = (v.genre or "").lower()
    blob = f"{n} {m} {g}"
    if v.instrumental_only or any(x in blob for x in (
        "ambient", "sleep", "meditative", "soaking", "atmospheric", "electronic atmospheric",
    )):
        return "still_waters"
    if any(x in blob for x in ("jazz", "r&b", "rb soul", "lo-fi", "lo fi", "chillwave")):
        return "city_night"
    if any(x in blob for x in (
        "gospel", "worship", "choral", "hymn", "soul gospel", "prayer", "sacred",
    )):
        return "healing_grace"
    if any(x in blob for x in (
        "orchestral", "cinematic", "patriotic", "epic", "horror orchestral", "snowscape",
    )):
        return "light_ahead"
    if any(x in blob for x in ("folk", "acoustic", "americana", "reflective", "fireside")):
        return "still_waters"
    if any(x in blob for x in ("pop", "tropical", "party", "rock")):
        return "city_night"
    return "light_ahead"


def _load_suno_meta(v: Variant) -> tuple[dict[int, dict], dict[str, dict]]:
    path = DATA / v.holiday_key / f"{v.slug}.suno.json"
    if not path.is_file():
        return {}, {}
    data = json.loads(path.read_text())
    by_track: dict[int, dict] = {}
    by_slug: dict[str, dict] = {}
    for s in data.get("songs", []):
        track_no = int(s.get("track_no") or 0)
        if track_no:
            by_track[track_no] = s
        slug = str(s.get("slug") or "").strip()
        if slug:
            by_slug[slug] = s
    return by_track, by_slug


def _track_index_from_filename(name: str) -> int | None:
    m = re.search(r"_(\d{3})\.", name)
    if m:
        return int(m.group(1))
    m = re.search(r"_(\d{2})_", name)
    if m:
        return int(m.group(1))
    return None


def _meta_for_file(name: str, by_track: dict[int, dict], by_slug: dict[str, dict]) -> dict:
    stem = Path(name).stem
    for slug, sm in by_slug.items():
        if stem == slug or slug in stem:
            return sm
    idx = _track_index_from_filename(name)
    if idx and idx in by_track:
        return by_track[idx]
    return {}


def _album_context(v: Variant) -> dict:
    scene = infer_scene(v)
    return {
        "scene": scene,
        "scene_label": SCENE_LABEL.get(scene, scene),
        "voice": normalize_voice(v.voice),
        "holiday_key": v.holiday_key,
        "holiday_label": v.holiday_label,
        "variant_key": v.variant_key,
        "variant_name": v.name,
        "genre": v.genre,
        "mood": v.mood,
        "instrumental_only": v.instrumental_only,
        "youtube_title": v.youtube_title,
        "tags": v.tags,
        "pipeline": "holiday_2h",
        "slug": v.slug,
    }


def build_album(v: Variant, next_id: int, *, probe_duration: bool = False) -> tuple[dict | None, int]:
    cdir = INBOX / v.slug
    mp3s = sorted(
        p for p in (cdir.glob("*.mp3") if cdir.is_dir() else [])
        if not p.name.startswith("._")
    )
    if not mp3s:
        return None, next_id
    meta_by_track, meta_by_slug = _load_suno_meta(v)
    ctx = _album_context(v)
    album_title = v.thumbnail_title or v.name
    tracks = []
    for mp3 in mp3s:
        sm = _meta_for_file(mp3.name, meta_by_track, meta_by_slug)
        idx = int(sm.get("track_no") or 0) or _track_index_from_filename(mp3.name) or (len(tracks) + 1)
        title = str(sm.get("title") or f"Track {idx}")
        if title.startswith("Track ") and title[6:].isdigit():
            fallback = meta_by_track.get(idx, {})
            title = str(fallback.get("title") or title)
        lyrics = str(sm.get("lyrics_prompt") or sm.get("lyrics") or "")
        song_id = f"en_v2_{next_id:04d}"
        next_id += 1
        track = {
            "song_id": song_id,
            "index": idx,
            "title": title,
            "full_title": f"{album_title} — {title}",
            "audio_path": str(mp3),
            "audio_file": mp3.name,
            "song_slug": str(sm.get("slug") or ""),
            "lyrics": lyrics,
            "category": v.slug,
            "album_title": album_title,
            **ctx,
            "instrumental": bool(sm.get("instrumental") if "instrumental" in sm else v.instrumental_only),
        }
        if probe_duration:
            dur = probe_duration_sec(mp3)
            if dur is not None:
                track["duration_sec"] = dur
        tracks.append(track)
    tracks.sort(key=lambda t: t["index"])
    return {
        "category": v.slug,
        "album_title": album_title,
        "track_count": len(tracks),
        "tracks": tracks,
        **ctx,
    }, next_id


def register_variants(
    *,
    include_light_en: bool = True,
    min_tracks: int = 1,
    probe_duration: bool = False,
) -> dict:
    cfg = load_config()
    catalog = load_catalog()
    albums = catalog.get("albums", [])
    all_slugs = {v.slug for v in cfg.all_variants()}
    albums = [a for a in albums if a.get("category") not in all_slugs]
    next_id = max_song_id(albums) + 1

    added = []
    skipped = []
    for v in cfg.all_variants():
        album, next_id = build_album(v, next_id, probe_duration=probe_duration)
        if album is None:
            skipped.append((v.slug, "no mp3"))
            continue
        if album["track_count"] < min_tracks:
            skipped.append((v.slug, f"only {album['track_count']} tracks"))
            continue
        albums.append(album)
        added.append((v.slug, album["track_count"]))

    catalog["albums"] = albums
    finalize_catalog(catalog)
    backup = save_catalog(catalog)

    light_en = None
    if include_light_en:
        r = subprocess.run(
            [
                sys.executable,
                str(REPO / "scripts/music_library/register_christmas_light_en.py"),
                *(["--probe"] if probe_duration else []),
            ],
            capture_output=True, text=True,
        )
        light_en = {"rc": r.returncode, "stdout": r.stdout.strip(), "stderr": r.stderr.strip()}
        catalog = load_catalog()
        finalize_catalog(catalog)
        save_catalog(catalog)

    index = build_manifest(probe=probe_duration)
    HOLIDAY_INDEX.parent.mkdir(parents=True, exist_ok=True)
    HOLIDAY_INDEX.write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    return {
        "backup": str(backup),
        "catalog": str(CATALOG),
        "holiday_index": str(HOLIDAY_INDEX),
        "total_songs": catalog["total_songs"],
        "added": added,
        "skipped": skipped,
        "light_en": light_en,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-light-en", action="store_true")
    ap.add_argument("--min-tracks", type=int, default=1)
    ap.add_argument("--probe", action="store_true", help="ffprobe each mp3 for duration_sec")
    args = ap.parse_args()
    r = register_variants(
        include_light_en=not args.no_light_en,
        min_tracks=args.min_tracks,
        probe_duration=args.probe,
    )
    print(f"backup -> {r['backup']}")
    print(f"catalog -> {r['catalog']}  total_songs={r['total_songs']}")
    print(f"holiday index -> {r['holiday_index']}")
    print(f"\nregistered ({len(r['added'])}):")
    for slug, n in r["added"]:
        print(f"  {slug}: {n} tracks")
    if r["skipped"]:
        print(f"\nskipped ({len(r['skipped'])}):")
        for slug, why in r["skipped"][:15]:
            print(f"  {slug}: {why}")
        if len(r["skipped"]) > 15:
            print(f"  ... +{len(r['skipped'])-15} more")
    if r["light_en"]:
        print("\nlight-en re-register:")
        print(r["light_en"]["stdout"] or r["light_en"]["stderr"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
