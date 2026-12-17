#!/usr/bin/env python3
"""Post-generation finalize for music-library supplement Wave 1.

Run AFTER run_supplement_wave1.sh finishes generating audio:
  1. Rebuild albums_en.json (EN supplement ingest).
  2. Append PD title_map entries for newly generated classical files.
  3. Verify distinct-title counts per emotion bucket (EN) and per style (PD).

Idempotent: only maps classical files that actually exist; skips keys already present.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PD_CATALOG = REPO / "scripts" / "suno" / "stateverge_public_domain_classic_catalog.json"
TITLE_MAP = REPO / "config" / "stateverge_public_domain_classic_title_map.json"
PD_AUDIO = Path("/Volumes/SV_BACKUP/suno/stateverge_public_domain_classic")
EN_ALBUMS = REPO / "data" / "music_library" / "en_v2" / "albums_en.json"
TAXONOMY = REPO / "config" / "stateverge_light_emotion_taxonomy.json"

VERSION_LABELS = {
    "lofi": "Lo-Fi", "ambient": "Ambient", "cinematic": "Cinematic",
    "vocal": "Vocal", "instrumental": "Instrumental", "swing": "Swing",
    "strings": "Strings", "orchestral": "Orchestral", "piano": "Piano",
}


def _version_label(version_key: str) -> str:
    suffix = version_key.split("_")[-1]
    return VERSION_LABELS.get(suffix, suffix.capitalize())


def rebuild_en() -> None:
    print("== rebuilding albums_en.json ==")
    subprocess.run([sys.executable, str(REPO / "scripts" / "music_en" / "build_albums_en.py")], check=False)


def update_pd_title_map() -> None:
    print("\n== updating PD classical title_map ==")
    catalog = json.loads(PD_CATALOG.read_text(encoding="utf-8"))
    classical = next((a for a in catalog if a["category"] == "classical"), None)
    if not classical:
        print("no classical album in catalog")
        return
    variants = classical["prompt_variants"]
    tm = json.loads(TITLE_MAP.read_text(encoding="utf-8"))
    folder = PD_AUDIO / "classical"
    existing_files = {p.name for p in folder.iterdir() if p.is_file() and not p.name.startswith("._")} if folder.is_dir() else set()

    added = 0
    for idx, v in enumerate(variants):
        seq = idx + 1
        stem = f"classical_{seq:03d}"
        key = f"classical/{stem}"
        if key in tm:
            continue
        if not any(stem + ext in existing_files for ext in (".mp3", ".wav", ".m4a", ".flac")):
            continue  # audio not generated yet
        base = v["song_title"]
        tm[key] = {
            "song_title": f"{base} · {_version_label(v['version_key'])}",
            "base_title": base,
            "version_key": v["version_key"],
            "scene": v.get("scene", "skyline_timelapse"),
            "composer": v.get("composer", ""),
            "no_vocals": bool(v.get("no_vocals", True)),
            "skip_lyrics_check": True,
        }
        added += 1
    TITLE_MAP.write_text(json.dumps(tm, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    n_classical = sum(1 for k in tm if k.startswith("classical/"))
    print(f"title_map: +{added} new classical entries (total classical: {n_classical})")


def verify() -> None:
    print("\n== verification ==")
    # EN distinct titles per emotion (from taxonomy + actually-ingested audio)
    tax = json.loads(TAXONOMY.read_text(encoding="utf-8"))
    songs = tax["songs"]
    albums = json.loads(EN_ALBUMS.read_text(encoding="utf-8")) if EN_ALBUMS.exists() else {"songs_flat": []}
    ingested_titles = {s["title"] for s in albums.get("songs_flat", [])}
    from collections import Counter
    tax_by_emo: Counter = Counter(v["primary"] for v in songs.values())
    # distinct titles per emotion that have at least one ingested audio file
    avail: Counter = Counter()
    for title, meta in songs.items():
        if title in ingested_titles:
            avail[meta["primary"]] += 1
    print("EN taxonomy distinct titles per emotion:", dict(tax_by_emo))
    print("EN with ingested audio per emotion:      ", dict(avail))
    print(f"EN total ingested tracks: {len(albums.get('songs_flat', []))}")

    # PD classical audio count
    folder = PD_AUDIO / "classical"
    if folder.is_dir():
        n = sum(1 for p in folder.iterdir() if p.is_file() and not p.name.startswith("._") and p.suffix.lower() in (".mp3", ".wav"))
        print(f"PD classical audio files: {n}")


def main() -> None:
    rebuild_en()
    update_pd_title_map()
    verify()


if __name__ == "__main__":
    main()
