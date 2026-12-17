"""Public Domain Classic — YouTube metadata (synced to MV pipeline)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from stateverge_music.config import load_config
from stateverge_music.titles import format_youtube_title, infer_scene_from_title, load_title_style


def _load_emotion_taxonomy() -> dict[str, Any]:
    cfg = load_config()
    path = Path(str(cfg.get("emotion_taxonomy_json") or "")).expanduser()
    if not path.is_file():
        repo = Path(str(cfg.get("stateverge_repo") or "/Users/ziweizhang/StateVerge")).expanduser()
        path = repo / "config" / "stateverge_public_domain_classic_emotion_taxonomy.json"
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def emotion_override(display: str, album_folder: str) -> dict[str, Any] | None:
    """Map an instrumental track (by style folder) to its use-case YouTube framing."""
    tax = _load_emotion_taxonomy()
    emos = tax.get("emotions") or {}
    smap = tax.get("source_map") or {}
    route = smap.get(str(album_folder or ""))
    if not route:
        return None
    e = emos.get(route.get("primary")) or {}
    if not e:
        return None
    tpl = str((tax.get("title_rules") or {}).get("youtube_title_template") or "{song_title}")
    kws = ", ".join((e.get("search_keywords") or [])[:2])
    title = tpl.format(song_title=display, use_case_phrase=e.get("use_case_phrase", ""), keywords=kws)
    if len(title) > 100:
        title = tpl.format(song_title=display, use_case_phrase=e.get("use_case_phrase", ""),
                           keywords=(e.get("search_keywords") or [""])[0])[:100]
    return {
        "title": title,
        "keywords": list(e.get("search_keywords") or []),
        "opener": str(e.get("playlist_desc") or "").strip(),
        "thumbnail_text": str(e.get("thumbnail_text") or "").strip(),
        "emotion": str(route.get("primary") or ""),
    }


def build_youtube_metadata(
    *,
    artist_id: str,
    song_title: str,
    album_folder: str,
    public_title: str = "",
) -> dict[str, Any]:
    _ = artist_id
    cfg = load_config()
    style = load_title_style()
    brand = str(cfg.get("channel_brand") or "StateVerge Public Domain Classic")
    yt_title = str(cfg.get("youtube_channel_title") or brand)
    yt_id = str(cfg.get("youtube_channel_id") or "").strip()
    tagline = str(cfg.get("channel_tagline") or "Public Domain Classics Reimagined · NYC Cinematic Music")

    display = (public_title or song_title).strip()
    scene = infer_scene_from_title(display, album_folder)
    title = format_youtube_title(display, album_folder=album_folder)

    description = f"""{display}

{tagline}

Public domain composition · AI reimagined arrangement · real New York City visuals.
Altered or synthetic audio disclosed.

Channel: {yt_title}

Filmed and produced by StateVerge.

#StateVerge #PublicDomain #ClassicalMusic #NYCMusic #StudyMusic #AIMusic #RelaxingMusic
""".strip()

    tags = [
        "StateVerge",
        "Public Domain Classic",
        display,
        album_folder,
        scene,
        "NYC Music",
        "Study Music",
        "Relaxing Music",
        "Cinematic Music",
        "4K NYC",
    ]
    banned = {str(x).lower() for x in (style.get("banned_title_patterns") or [])}
    tags = [t for t in tags if t and t.lower() not in banned]

    emo = emotion_override(display, album_folder)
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
        "tags": tags,
        "tags_csv": ",".join(tags),
        "channel_brand": brand,
        "youtube_channel_title": yt_title,
        "youtube_channel_id": yt_id,
        "public_title": display,
        "scene": scene,
        "emotion": emotion,
        "thumbnail_text": thumbnail_text,
    }
