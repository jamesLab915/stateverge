"""Shared helpers for albums_en.json maintenance."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

CATALOG = Path("/Users/ziweizhang/StateVerge/data/music_library/en_v2/albums_en.json")
FFPROBE = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"


def load_catalog(path: Path = CATALOG) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save_catalog(catalog: dict, path: Path = CATALOG, *, backup: bool = True) -> Path | None:
    if backup and path.is_file():
        bak = path.with_suffix(".json.bak")
        shutil.copy(path, bak)
    path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path.with_suffix(".json.bak") if backup else None


def max_song_id(albums: list[dict]) -> int:
    mx = 0
    for album in albums:
        for track in album.get("tracks") or []:
            sid = str(track.get("song_id") or "")
            if sid.startswith("en_v2_"):
                try:
                    mx = max(mx, int(sid.split("_")[-1]))
                except ValueError:
                    pass
    return mx


def rebuild_songs_flat(albums: list[dict]) -> list[dict]:
    flat: list[dict] = []
    for album in albums:
        for track in album.get("tracks") or []:
            flat.append(dict(track))
    return flat


def finalize_catalog(catalog: dict) -> dict:
    albums = catalog.get("albums") or []
    catalog["songs_flat"] = rebuild_songs_flat(albums)
    catalog["total_songs"] = len(catalog["songs_flat"])
    return catalog


def probe_duration_sec(path: Path) -> float | None:
    if not FFPROBE or not path.is_file():
        return None
    try:
        r = subprocess.run(
            [
                FFPROBE,
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        return round(float((r.stdout or "0").strip().splitlines()[0]), 1)
    except (ValueError, IndexError, OSError):
        return None
