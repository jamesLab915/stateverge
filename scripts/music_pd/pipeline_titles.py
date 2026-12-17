"""Public Domain Classic — title + YouTube SEO (synced to MV pipeline)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from stateverge_music.artist import resolve_song_title
from stateverge_music.config import load_config


def _style_path() -> Path:
    cfg = load_config()
    p = Path(str(cfg.get("title_style_json") or "")).expanduser()
    if p.is_file():
        return p
    repo = Path(str(cfg.get("stateverge_repo") or "/Users/ziweizhang/StateVerge"))
    return repo / "config" / "music_pd_title_style.json"


def load_title_style() -> dict[str, Any]:
    try:
        return json.loads(_style_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def infer_scene_from_title(song_title: str, album_folder: str = "") -> str:
    album = (album_folder or "").lower()
    if album in ("classical", "hymn", "folk", "jazz"):
        return album
    return "default"


def resolve_public_title(
    album_folder: str,
    track_file: str,
    *,
    audio_key: str = "",
    catalog_title: str = "",
) -> tuple[str, str]:
    _ = audio_key
    title = (catalog_title or resolve_song_title(album_folder, track_file)[0]).strip()
    return title, "catalog_title" if catalog_title else "catalog_match"


def format_youtube_title(
    public_title: str,
    *,
    artist_id: str = "",
    album_folder: str = "",
) -> str:
    _ = artist_id
    style = load_title_style()
    scene = infer_scene_from_title(public_title, album_folder)
    templates: dict[str, str] = style.get("title_templates") or {}
    tpl = templates.get(scene) or templates.get("default") or "{public_title}"
    return tpl.format(public_title=public_title.strip())[:100]
