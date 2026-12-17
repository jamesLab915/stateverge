"""StateVerge Music 国语 — title resolution + SEO YouTube titles (synced to pipeline)."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from stateverge_music.config import load_config


def _style_path() -> Path:
    cfg = load_config()
    p = Path(str(cfg.get("title_style_json") or "")).expanduser()
    if p.is_file():
        return p
    return Path(__file__).resolve().parent.parent / "config" / "music_title_style.json"


def load_title_style() -> dict[str, Any]:
    path = _style_path()
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def infer_scene_from_title(song_title: str, album_folder: str = "") -> str:
    t = song_title or ""
    album = album_folder or ""
    if any(k in t for k in ("机场", "车站", "渡轮", "告别", "离别", "旅程", "远行", "思乡")):
        return "ferry_farewell_journey"
    if any(k in t for k in ("距离", "思念", "远星", "彼岸")) and any(
        k in t for k in ("独自", "轻轻", "若", "远")
    ):
        return "ferry_farewell_journey"
    if any(k in t for k in ("午夜", "城市", "深夜", "失眠")):
        return "midnight_city_insomnia"
    if any(k in t for k in ("雨夜", "窗边", "雨敲", "咖啡馆")):
        return "rainy_window_farewell"
    if any(k in t for k in ("海边", "海滩", "海浪", "日出", "天际", "山间", "公路", "日落")):
        return "open_road_forward"
    if "healing" in album:
        return "rainy_window_farewell"
    return "default"


def _stable_slot(audio_key: str) -> int:
    digest = hashlib.sha256(audio_key.encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def _catalog_slot(album_folder: str, track_file: str, audio_key: str) -> int:
    try:
        from stateverge_music.audio_scan import discover_audio_files
        from stateverge_music.ledger import audio_fingerprint, get_entry

        keys: list[str] = []
        for path in discover_audio_files():
            row = get_entry(audio_fingerprint(path)) or {}
            keys.append(str(row.get("audio_key") or audio_fingerprint(path)))
        if audio_key in keys:
            return keys.index(audio_key)
    except Exception:
        pass
    return _stable_slot(f"{album_folder}:{track_file}:{audio_key}")


def _pick(seq: list[str], slot: int) -> str:
    if not seq:
        return "深夜咖啡馆"
    return seq[slot % len(seq)]


def _compose_hope_nature(style: dict[str, Any], slot: int) -> str:
    hope = _pick(list(style.get("hope_words") or []), slot)
    nature = _pick(list(style.get("nature_words") or []), slot // 3)
    conn = _pick(list(style.get("nature_connectors") or ["之外"]), slot // 5)
    return f"{hope} {conn} {nature}"


def _compose_faith_city(style: dict[str, Any], slot: int) -> str:
    faith = _pick(list(style.get("faith_words") or []), slot // 2)
    city = _pick(list(style.get("city_words") or []), slot)
    conn = _pick(list(style.get("city_connectors") or ["之上"]), slot // 7)
    return f"{faith} {conn} {city}"


def _compose_prayer(style: dict[str, Any], slot: int) -> str:
    return _pick(list(style.get("prayer_titles") or []), slot)


def _is_banned(title: str, style: dict[str, Any]) -> bool:
    low = title.lower()
    for pat in style.get("banned_title_patterns") or []:
        if str(pat).lower() in low:
            return True
    if re.search(r"#\d{2,3}\b", title):
        return True
    if re.search(r"\b20\d{2}\b", title):
        return True
    return False


def _title_taken(title: str, *, except_audio_key: str = "") -> bool:
    title_norm = title.strip().lower()
    if not title_norm:
        return False
    try:
        from stateverge_music.ledger import list_entries

        for row in list_entries():
            if str(row.get("audio_key") or "") == except_audio_key:
                continue
            other = str(row.get("public_title") or row.get("song_title") or "").strip().lower()
            if other and other == title_norm:
                return True
    except Exception:
        pass
    return False


def _composed_unique_title(style: dict[str, Any], slot: int, *, except_audio_key: str) -> tuple[str, str]:
    for offset in range(48):
        s = slot + offset
        mode = s % 3
        if mode == 0:
            title = _compose_hope_nature(style, s)
            source = "hope_nature"
        elif mode == 1:
            title = _compose_faith_city(style, s)
            source = "faith_city"
        else:
            title = _compose_prayer(style, s)
            source = "prayer"
        if _is_banned(title, style):
            continue
        if not _title_taken(title, except_audio_key=except_audio_key):
            return title, source
    return "深夜咖啡馆", "composed_fallback"


def resolve_public_title(
    album_folder: str,
    track_file: str,
    *,
    audio_key: str = "",
    catalog_title: str = "",
) -> tuple[str, str]:
    style = load_title_style()
    key = audio_key or f"{album_folder}:{track_file}"
    slot = _catalog_slot(album_folder, track_file, key)
    prefer_catalog = style.get("prefer_catalog_title", True)

    catalog = str(catalog_title or "").strip()
    if prefer_catalog and catalog and not _is_banned(catalog, style):
        return catalog, "catalog_title"

    title, source = _composed_unique_title(style, slot, except_audio_key=key)
    return title, source


def _normalize_artist(artist_id: str) -> str:
    artist = str(artist_id or "James-SV").strip()
    if artist.lower().startswith("james"):
        return "James-SV"
    if artist.lower().startswith("fiona"):
        return "Fiona-SV"
    return artist or "James-SV"


def format_youtube_title(
    public_title: str,
    *,
    artist_id: str = "James-SV",
    album_folder: str = "",
) -> str:
    style = load_title_style()
    title = public_title.strip()
    artist = _normalize_artist(artist_id)
    scene = infer_scene_from_title(title, album_folder)
    templates: dict[str, str] = style.get("title_templates") or {}
    tpl = templates.get(scene) or templates.get("default") or style.get("youtube_title_format") or "{public_title}"
    if "{public_title}" in tpl and "{artist}" in tpl:
        out = tpl.format(public_title=title, artist=artist)
    elif "{public_title}" in tpl:
        out = tpl.format(public_title=title)
    else:
        out = f"{title} {tpl}".strip()
    return out.strip()[:100]
