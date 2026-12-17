"""StateVerge Music 国语 — YouTube metadata (synced to pipeline)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from stateverge_music.artist import resolve_artist_display
from stateverge_music.config import load_config
from stateverge_music.titles import format_youtube_title, infer_scene_from_title, load_title_style


def _load_emotion_taxonomy() -> dict[str, Any]:
    cfg = load_config()
    path = Path(str(cfg.get("emotion_taxonomy_json") or "")).expanduser()
    if not path.is_file():
        repo = Path(str(cfg.get("stateverge_repo") or "/Users/ziweizhang/StateVerge")).expanduser()
        path = repo / "config" / "stateverge_music_zh_emotion_taxonomy.json"
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _zh_classify(tax: dict[str, Any], song_title: str, album_folder: str) -> str | None:
    """Best emotion bucket for a 国语 song by title keywords; fall back to mood."""
    emos = tax.get("emotions") or {}
    best, best_score, best_order = None, 0, 999
    for ek, e in emos.items():
        hits = sum(1 for kw in (e.get("title_keywords") or []) if kw and kw in song_title)
        order = int(e.get("order") or 999)
        if hits > best_score or (hits == best_score and hits > 0 and order < best_order):
            best, best_score, best_order = ek, hits, order
    if best and best_score > 0:
        return best
    m = re.match(r"sv_v3_zh_(.+?)_\d+", str(album_folder or ""))
    key = m.group(1) if m else str(album_folder or "")
    route = (tax.get("source_map") or {}).get(key)
    return route.get("primary") if route else None


def emotion_override(display: str, album_folder: str) -> dict[str, Any] | None:
    """Map a 国语 song (by title keywords, then mood) to its emotion-first framing."""
    tax = _load_emotion_taxonomy()
    emos = tax.get("emotions") or {}
    bucket = _zh_classify(tax, display, album_folder)
    if not bucket:
        return None
    e = emos.get(bucket) or {}
    if not e:
        return None
    kws = " ".join((e.get("search_keywords") or [])[:3])
    tpl = str((tax.get("title_rules") or {}).get("youtube_title_template") or "{song_title}")
    title = tpl.format(hook=e.get("hook", ""), song_title=display, keywords=kws)[:90]
    return {
        "title": title,
        "keywords": list(e.get("search_keywords") or []),
        "opener": str(e.get("playlist_desc") or "").strip(),
        "thumbnail_text": str(e.get("thumbnail_text") or "").strip(),
        "emotion": bucket,
    }


def build_youtube_metadata(
    *,
    artist_id: str,
    song_title: str,
    album_folder: str,
    public_title: str = "",
) -> dict[str, Any]:
    cfg = load_config()
    style = load_title_style()
    brand = str(cfg.get("channel_brand") or "StateVerge Music 国语")
    yt_title = str(cfg.get("youtube_channel_title") or cfg.get("channel_name") or brand)
    yt_id = str(cfg.get("youtube_channel_id") or "").strip()
    tagline = str(cfg.get("channel_tagline") or "")
    artist_name = resolve_artist_display(artist_id)

    display = (public_title or song_title).strip()
    scene = infer_scene_from_title(display, album_folder)
    title = format_youtube_title(display, artist_id=artist_id, album_folder=album_folder)

    description = f"""{display}

{tagline}

原创华语情歌，搭配纽约城市电影感画面 — 治愈、思念、成长与陪伴。

演唱：{artist_name}
频道：{yt_title}

订阅 {yt_title}，获取更多华语原创 MV。

Filmed and produced by StateVerge.

#StateVerge #StateVergeMusic #华语音乐 #中文MV #国语音乐 #NYCMusic #JamesSV #FionaSV
""".strip()

    tags = [
        "StateVerge",
        "StateVerge Music",
        "国语音乐",
        "华语音乐",
        "中文MV",
        brand,
        display,
        artist_name,
        "NYC Music",
        "Cinematic Music Video",
        "原创音乐",
    ]
    banned = {str(x).lower() for x in (style.get("banned_title_patterns") or [])}
    tags = [t for t in tags if t.lower() not in banned]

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
