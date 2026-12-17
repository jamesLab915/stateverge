"""StateVerge Music (EN) — YouTube metadata with SEO title templates (synced to pipeline)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from stateverge_music.artist import resolve_album_scene, resolve_playlist_meta
from stateverge_music.config import load_config


def _load_copy_templates() -> dict[str, Any]:
    cfg = load_config()
    path = Path(str(cfg.get("copy_templates_json") or "")).expanduser()
    if not path.is_file():
        repo = Path(str(cfg.get("stateverge_repo") or "")).expanduser()
        path = repo / "config" / "stateverge_music_en_copy_templates.json"
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _load_emotion_taxonomy() -> dict[str, Any]:
    cfg = load_config()
    path = Path(str(cfg.get("emotion_taxonomy_json") or "")).expanduser()
    if not path.is_file():
        repo = Path(str(cfg.get("stateverge_repo") or "/Users/ziweizhang/StateVerge")).expanduser()
        path = repo / "config" / "stateverge_light_emotion_taxonomy.json"
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def emotion_override(display: str) -> dict[str, Any] | None:
    """Map a real song title to its emotion-first YouTube framing.

    Returns None when no taxonomy match (caller keeps existing SEO title).
    The burn-in title card is untouched — this only affects the search layer.
    """
    tax = _load_emotion_taxonomy()
    songs = tax.get("songs") or {}
    emos = tax.get("emotions") or {}
    s = songs.get(display.strip())
    if not s:
        return None
    e = emos.get(s.get("primary")) or {}
    return {
        "title": str(s.get("emotion_title") or "").strip()[:100],
        "keywords": list(e.get("search_keywords") or []),
        "opener": str(e.get("playlist_desc") or "").strip(),
        "thumbnail_text": str(e.get("thumbnail_text") or "").strip(),
        "playlist": str(e.get("playlist_name") or "").strip(),
        "emotion": str(s.get("primary") or ""),
    }


def infer_scene_from_title(song_title: str, current_title: str = "") -> str:
    blob = f"{song_title} {current_title}".lower()
    if any(k in blob for k in ("midnight", "city sleeps", "night", "manhattan", "skyline", "city lights")):
        return "city_night"
    if any(k in blob for k in ("ferry", "journey", "road", "drive", "dawn", "ahead", "harbor", "long")):
        return "light_ahead"
    if any(k in blob for k in ("waters", "still", "letting go", "quiet waters", "rest my soul", "carry me")):
        return "still_waters"
    return "healing_grace"


def build_youtube_metadata(
    *,
    artist_id: str,
    song_title: str,
    album_folder: str,
    public_title: str = "",
) -> dict[str, Any]:
    cfg = load_config()
    templates = _load_copy_templates()
    brand = str(cfg.get("channel_brand") or templates.get("brand") or "StateVerge Music")
    yt_title = str(cfg.get("youtube_channel_title") or cfg.get("channel_name") or "StateVerge Music")
    yt_id = str(cfg.get("youtube_channel_id") or "").strip()
    channel_url = str(
        templates.get("channel_url") or "https://www.youtube.com/channel/UCmnxvL9-ei3jM2Br3wBhuUQ"
    )

    display = (public_title or song_title).strip()
    album_scene = resolve_album_scene(album_folder)
    title_scene = infer_scene_from_title(display)
    scene = title_scene if title_scene != "healing_grace" else album_scene

    title_tpl = (templates.get("title_templates") or {}).get(scene) or (
        '"{song_title}" · {artist} · Quiet Song for Rest · Sleep Music'
    )
    title = title_tpl.format(song_title=display, artist=artist_id).strip()[:100]

    pl = resolve_playlist_meta(scene)
    nyc_location = pl.get("nyc_location") or "New York City"
    opening = (templates.get("opening_lines") or {}).get(scene) or (
        "For the moments when even rest feels heavy."
    )
    carry = str(templates.get("carry_lines_default") or "").strip()
    desc_tpl = str(templates.get("description_template") or "").strip()
    if desc_tpl:
        description = desc_tpl.format(
            opening_line=opening,
            song_title=display,
            artist=artist_id,
            nyc_location=nyc_location,
            carry_lines=carry,
            playlist_name=pl.get("name") or "StateVerge Music",
            playlist_url=pl.get("url") or channel_url,
            channel_url=channel_url,
        )
    else:
        description = f"{display}\n\n{opening}\n\nFilmed across {nyc_location}."

    tags: list[str] = list(templates.get("tags_required") or [])
    tags.extend((templates.get("tags_by_scene") or {}).get(scene) or [])
    tags.extend(templates.get("tags_faith_low_weight") or [])
    tags.extend([display, artist_id])
    avoid = {str(x).lower() for x in (templates.get("seo_avoid") or [])}
    tags = list(dict.fromkeys(t for t in tags if t and t.lower() not in avoid))

    emo = emotion_override(display)
    emotion = ""
    thumbnail_text = ""
    if emo:
        if emo["title"]:
            title = emo["title"]
        if emo["keywords"]:
            tags = list(dict.fromkeys([*emo["keywords"], *tags]))
        if emo["opener"]:
            description = f"{emo['opener']}\n\n{description}"
        emotion = emo["emotion"]
        thumbnail_text = emo["thumbnail_text"]

    return {
        "title": title,
        "description": description,
        "tags": tags[:12],
        "tags_csv": ",".join(tags[:12]),
        "channel_brand": brand,
        "youtube_channel_title": yt_title,
        "youtube_channel_id": yt_id,
        "public_title": display,
        "scene": scene,
        "emotion": emotion,
        "thumbnail_text": thumbnail_text,
    }
