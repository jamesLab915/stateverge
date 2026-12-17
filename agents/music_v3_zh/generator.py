"""StateVerge Music V3 — full package generator."""
from __future__ import annotations

import hashlib
import json
import random
from pathlib import Path
from typing import Any

from agents.music_differentiation_axes import is_axis_diverse
from agents.music_v3_zh.burn_in import build_burn_in_plan
from agents.music_v3_zh.constants import BANNED_TITLE_PATTERNS, GENRE_VIDEO_TAGS, GENRES
from agents.music_v3_zh.dedup import is_duplicate, load_registry, register_package
from agents.music_v3_zh.differentiation import pick_combo
from agents.music_v3_zh.lyrics import (
    build_description,
    build_hashtags,
    build_lyrics,
    build_suno_prompt,
    build_thumbnail,
    build_title,
)

_REPO = Path(__file__).resolve().parents[2]
CONFIG_PATH = _REPO / "config" / "stateverge_music_v3_zh.json"


def load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _artist_name(artist_key: str, cfg: dict[str, Any]) -> str:
    artists = cfg.get("artists") or {}
    return str(artists.get(artist_key) or "Fiona-SV")


def _video_theme(genre: str) -> str:
    tags = GENRE_VIDEO_TAGS.get(genre, GENRE_VIDEO_TAGS.get("emotional_pop", ()))
    return " · ".join(tags[:6])


def generate_package(
    *,
    genre: str | None = None,
    seed: int | None = None,
    track_id: str = "",
    used_titles: set[str] | None = None,
    registry: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    cfg = load_config()
    slot = seed if seed is not None else random.randint(0, 2**31 - 1)
    combo = pick_combo(genre=genre, seed=slot)
    used = used_titles or set()

    title = build_title(combo, slot, used=used)
    artist = _artist_name(combo["artist_key"], cfg)
    lyrics = build_lyrics(combo, title, slot)
    prompt = build_suno_prompt(combo, title, slot)

    from agents.music_v3_zh.quotes import pick_quotes

    qmin = int(cfg.get("quote_count_min") or 15)
    qmax = int(cfg.get("quote_count_max") or 30)
    quotes = pick_quotes(count=(qmin + qmax) // 2, seed=slot, emotion=combo["emotion"], genre=combo["genre"])

    tid = track_id or hashlib.sha256(f"{title}|{slot}|{combo['scene']}".encode()).hexdigest()[:16]
    dur = float(cfg.get("duration_hint_sec") or 240)

    pkg = {
        "title": title,
        "genre": combo["genre"],
        "emotion": combo["emotion"],
        "scene": combo["scene"],
        "scene_zh": combo["scene_zh"],
        "vocal": combo["vocal"],
        "music_style": combo["music_style"],
        "artist": artist,
        "artist_key": combo["artist_key"],
        "suno_prompt": prompt,
        "lyrics": lyrics,
        "quotes": quotes,
        "video_theme": _video_theme(combo["genre"]),
        "burn_in_plan": build_burn_in_plan(
            title=title,
            artist=artist,
            lyrics=lyrics,
            quotes=quotes,
            duration_sec=dur,
            seed=slot,
        ),
        "thumbnail_text": build_thumbnail(title, slot),
        "description": build_description(title, combo, artist),
        "hashtags": build_hashtags(combo, title),
        "track_id": tid,
        "slot": slot,
        "version": "v3",
        "differentiation_axes": combo.get("differentiation_axes") or {},
    }

    for banned in BANNED_TITLE_PATTERNS:
        if banned in pkg["title"]:
            raise ValueError(f"banned title pattern: {banned}")

    dup, reason = is_duplicate(pkg, entries=registry)
    if dup:
        pkg["_duplicate"] = reason
    return pkg


def generate_unique_package(
    *,
    genre: str | None = None,
    base_seed: int = 0,
    max_attempts: int | None = None,
    used_titles: set[str] | None = None,
    registry: list[dict[str, Any]] | None = None,
    axis_peers: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    used = used_titles or set()
    reg = registry if registry is not None else load_registry()
    peers = axis_peers if axis_peers is not None else reg
    attempts = max_attempts or max(512, 192 + len(reg) * 2)
    for attempt in range(attempts):
        pkg = generate_package(
            genre=genre,
            seed=base_seed + attempt * 7919,
            used_titles=used,
            registry=reg,
        )
        if pkg.get("_duplicate"):
            continue
        axes = pkg.get("differentiation_axes") or {}
        ok_axes, _ = is_axis_diverse(axes, peers, min_diff=3, window=24)
        if not ok_axes:
            continue
        title = str(pkg.get("title") or "").strip()
        if title:
            used.add(title)
        return pkg
    raise RuntimeError(f"failed to generate unique package after {attempts} attempts (genre={genre})")


def generate_batch(
    count: int,
    *,
    genre: str | None = None,
    seed: int = 42,
    register: bool = True,
) -> list[dict[str, Any]]:
    reg = load_registry()
    used: set[str] = {str(r.get("title") or "") for r in reg}
    out: list[dict[str, Any]] = []
    for i in range(count):
        slot_genre = genre or GENRES[i % len(GENRES)]
        pkg = generate_unique_package(
            genre=slot_genre,
            base_seed=seed + i * 1543,
            used_titles=used,
            registry=reg + out,
            axis_peers=reg + out,
        )
        out.append(pkg)
        if register:
            reg.append({
                "track_id": pkg["track_id"],
                "title": pkg["title"],
                "genre": pkg["genre"],
                "scene": pkg["scene"],
                "lyrics": pkg["lyrics"],
                "suno_prompt": pkg["suno_prompt"],
                "quotes": pkg["quotes"],
                "thumbnail_text": pkg["thumbnail_text"],
                "differentiation_axes": pkg.get("differentiation_axes") or {},
            })
    if register:
        from agents.music_v3_zh.dedup import save_registry
        save_registry(reg)
    return out
