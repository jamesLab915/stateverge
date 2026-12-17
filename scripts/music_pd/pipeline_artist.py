"""Public Domain Classic — catalog + title resolution (synced to MV pipeline)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from stateverge_music.config import load_config


def load_album_catalog() -> list[dict[str, Any]]:
    cfg = load_config()
    path = Path(str(cfg.get("album_catalog_json") or "")).expanduser()
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return data if isinstance(data, list) else []


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(text or "").lower())


_TITLE_MAP_CACHE: dict[str, dict[str, Any]] | None = None


def _title_map_path() -> Path:
    """Locate the numbered-audio → real-song-title map.

    Audio files are named ``classical_001.mp3`` etc. (pure numbers), so the
    substring matcher below can never recover the real public-domain title.
    This explicit map (built in catalog order) gives each numbered file a real
    song name to burn on the title card instead of ``classical 002``.
    """
    cfg = load_config()
    explicit = cfg.get("audio_title_map_json")
    if explicit:
        return Path(str(explicit)).expanduser()
    root = str(cfg.get("project_root") or "")
    if root:
        cand = Path(root) / "config" / "audio_title_map.json"
        if cand.is_file():
            return cand
    repo = str(cfg.get("stateverge_repo") or "/Users/ziweizhang/StateVerge")
    return Path(repo) / "config" / "stateverge_public_domain_classic_title_map.json"


def _load_title_map() -> dict[str, dict[str, Any]]:
    global _TITLE_MAP_CACHE
    if _TITLE_MAP_CACHE is None:
        try:
            data = json.loads(_title_map_path().read_text(encoding="utf-8"))
            _TITLE_MAP_CACHE = data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            _TITLE_MAP_CACHE = {}
    return _TITLE_MAP_CACHE


def _match_variant(album_folder: str, track_file: str) -> dict[str, Any] | None:
    # 1) Authoritative numbered-file → catalog-title map (real song names).
    mapped = _load_title_map().get(f"{album_folder}/{Path(track_file).stem}")
    if mapped and str(mapped.get("song_title") or "").strip():
        return mapped
    stem = _norm(Path(track_file).stem)
    best: dict[str, Any] | None = None
    best_len = 0
    for album in load_album_catalog():
        folder = str(album.get("folder") or album.get("category") or "")
        if folder and folder != album_folder:
            continue
        for row in album.get("prompt_variants") or []:
            if not isinstance(row, dict):
                continue
            song = _norm(str(row.get("song_title") or ""))
            vk = _norm(str(row.get("version_key") or ""))
            if song and song in stem and len(song) >= best_len:
                if vk and vk not in stem:
                    continue
                best = row
                best_len = len(song)
    return best


def infer_artist_id(album_folder: str) -> tuple[str, str]:
    _ = album_folder
    return "StateVerge", "neutral"


def resolve_artist_display(artist_id: str) -> str:
    _ = artist_id
    return "StateVerge"


def resolve_content_package(album_folder: str, track_file: str) -> dict[str, Any] | None:
    row = _match_variant(album_folder, track_file)
    return dict(row) if row else None


def catalog_skip_lyrics(album_folder: str, track_file: str) -> bool:
    row = _match_variant(album_folder, track_file)
    if not row:
        return False
    return bool(row.get("skip_lyrics_check") or row.get("no_vocals"))


def resolve_song_lyrics(album_folder: str, track_file: str) -> tuple[str, str]:
    row = _match_variant(album_folder, track_file)
    if row:
        lyrics = str(row.get("lyrics") or "").strip()
        if lyrics:
            return lyrics, "album_catalog"
    return "", "missing"


def resolve_song_title(album_folder: str, track_file: str) -> tuple[str, str]:
    row = _match_variant(album_folder, track_file)
    if row:
        title = str(row.get("song_title") or row.get("title") or "").strip()
        if " — " in title:
            title = title.split(" — ", 1)[0].strip()
        if title:
            return title, "album_catalog"
    stem = Path(track_file).stem.replace("_", " ").strip()
    return stem or "Untitled", "filename"
