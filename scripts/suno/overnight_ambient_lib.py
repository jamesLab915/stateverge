"""StateVerge Music · Overnight Ambient — library helpers."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
CFG_PATH = REPO / "config" / "stateverge_music_overnight_ambient_v1.json"

VOICE_CLAUSE = {
    "James-SV": (
        "James-SV brand male vocal, warm baritone, gentle and reassuring, "
        "sincere and authentic, never dramatic or preachy"
    ),
    "Fiona-SV": (
        "Fiona-SV brand female vocal, warm gentle alto, comforting and sincere, "
        "intimate and peaceful, never dramatic or preachy"
    ),
}

BRAND_PREFIX = (
    "StateVerge Music Overnight Ambient, original English song, no covers, "
    "quiet songs for heavy seasons, faith-touched not preachy, long-listening safe dynamics, "
    "unique melody and lyrics for this track only"
)


def load_config() -> dict[str, Any]:
    return json.loads(CFG_PATH.read_text(encoding="utf-8"))


def format_suno_lyrics(lyrics: dict[str, Any]) -> str:
    parts: list[str] = []
    v1 = lyrics.get("verse1") or []
    if v1:
        parts.append("[Verse 1]")
        parts.extend(str(x) for x in v1)
        parts.append("")
    chorus = lyrics.get("chorus") or []
    if chorus:
        parts.append("[Chorus]")
        parts.extend(str(x) for x in chorus)
        parts.append("")
    v2 = lyrics.get("verse2") or []
    if v2:
        parts.append("[Verse 2]")
        parts.extend(str(x) for x in v2)
        parts.append("")
    if chorus:
        parts.append("[Chorus]")
        parts.extend(str(x) for x in chorus)
        parts.append("")
    outro = str(lyrics.get("outro") or "").strip()
    if outro:
        parts.append("[Outro]")
        parts.append(outro)
    return "\n".join(parts).strip()


def build_suno_prompt(song: dict[str, Any]) -> str:
    singer = str(song.get("singer") or "James-SV")
    voice = VOICE_CLAUSE.get(singer, VOICE_CLAUSE["James-SV"])
    style = str(song.get("style") or "").strip()
    theme = str(song.get("theme") or "").replace("_", " ")
    title = str(song.get("title") or "")
    return (
        f"{BRAND_PREFIX}, {voice}, theme: {theme}, title theme: {title}, {style}"
    )


def build_suno_style(song: dict[str, Any]) -> str:
    singer = str(song.get("singer") or "James-SV")
    style = str(song.get("style") or "").strip()
    return f"StateVerge Music Overnight Ambient, {singer}, English lyrics, {style}"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def validate_batch(songs: list[dict[str, Any]], *, cfg: dict[str, Any] | None = None) -> list[str]:
    cfg = cfg or load_config()
    rules = cfg.get("generation_rules") or {}
    errors: list[str] = []
    rotation = list(rules.get("singer_rotation") or ["James-SV", "Fiona-SV"])

    titles = [str(s.get("title") or "") for s in songs]
    if len(titles) != len(set(titles)):
        errors.append("duplicate titles in batch")

    themes = [str(s.get("theme") or "") for s in songs]
    if rules.get("no_adjacent_same_theme"):
        for i in range(len(themes) - 1):
            if themes[i] and themes[i] == themes[i + 1]:
                errors.append(f"adjacent duplicate theme: {themes[i]} at songs {i + 1}-{i + 2}")

    for i, song in enumerate(songs):
        sid = int(song.get("song_id") or (i + 1))
        exp_singer = rotation[(sid - 1) % len(rotation)]
        if str(song.get("singer") or "") != exp_singer:
            errors.append(f"song {sid}: expected singer {exp_singer}, got {song.get('singer')}")

    choruses = [" ".join(s.get("lyrics", {}).get("chorus") or []) for s in songs]
    for i in range(len(choruses)):
        for j in range(i + 1, len(choruses)):
            if _norm(choruses[i]) == _norm(choruses[j]):
                errors.append(f"duplicate chorus between songs {i + 1} and {j + 1}")

    banned = [str(x).lower() for x in (rules.get("banned_shared_phrases") or [])]
    for i, song in enumerate(songs):
        blob = _norm(json.dumps(song.get("lyrics") or {}))
        for phrase in banned:
            if phrase and phrase in blob:
                errors.append(f"song {i + 1}: banned phrase '{phrase}'")

    allowed = set(rules.get("themes_allowed") or cfg.get("themes_allowed") or [])
    if allowed:
        for i, theme in enumerate(themes):
            if theme and theme not in allowed:
                errors.append(f"song {i + 1}: theme '{theme}' not in allowed list")

    for i, song in enumerate(songs):
        lyrics = song.get("lyrics") or {}
        for key in rules.get("lyrics_structure") or ("verse1", "chorus", "verse2", "outro"):
            if key == "outro":
                if not str(lyrics.get("outro") or "").strip():
                    errors.append(f"song {i + 1}: missing outro")
            elif not lyrics.get(key):
                errors.append(f"song {i + 1}: missing lyrics.{key}")

    return errors


def load_batch_file(path: Path) -> tuple[str, list[dict[str, Any]]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        batch_id = path.stem
        return batch_id, raw
    batch_id = str(raw.get("batch_id") or path.stem)
    songs = raw.get("songs") or []
    return batch_id, songs


def volume_index_from_batch_id(batch_id: str) -> int:
    m = re.search(r"(\d+)\s*$", batch_id)
    return int(m.group(1)) if m else 1


def category_for_volume(vol: int, *, cfg: dict[str, Any] | None = None) -> str:
    cfg = cfg or load_config()
    prefix = str((cfg.get("suno_defaults") or {}).get("category_prefix") or "sv_overnight_ambient")
    return f"{prefix}_vol{vol:02d}"


def build_album_entry(batch_id: str, songs: list[dict[str, Any]], *, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    defaults = cfg.get("suno_defaults") or {}
    vol = volume_index_from_batch_id(batch_id)
    category = category_for_volume(vol, cfg=cfg)
    display = f"Overnight Ambient · Vol {vol:02d}"

    variants: list[dict[str, Any]] = []
    for song in songs:
        variants.append(
            {
                "title": str(song.get("title") or ""),
                "prompt": build_suno_prompt(song),
                "style": build_suno_style(song),
                "lyrics": format_suno_lyrics(song.get("lyrics") or {}),
                "singer": song.get("singer"),
                "theme": song.get("theme"),
                "position": song.get("position"),
                "song_id": song.get("song_id"),
            }
        )

    return {
        "category": category,
        "title": display,
        "style": variants[0]["style"] if variants else "",
        "prompt": variants[0]["prompt"] if variants else "",
        "no_vocals": bool(defaults.get("no_vocals", False)),
        "n_songs": int(defaults.get("n_songs") or 1),
        "wait_sec": int(defaults.get("wait_sec") or 900),
        "target": len(variants),
        "submissions_per_round": int(defaults.get("submissions_per_round") or 5),
        "submit_gap": int(defaults.get("submit_gap") or 8),
        "batch_delay": int(defaults.get("batch_delay") or 120),
        "prompt_variants": variants,
        "batch_version": "overnight_ambient_v1",
        "source_batch_id": batch_id,
        "series_id": cfg.get("series_id"),
    }


def validate_library(all_songs: list[dict[str, Any]], *, cfg: dict[str, Any] | None = None) -> list[str]:
    cfg = cfg or load_config()
    rules = cfg.get("generation_rules") or {}
    errors: list[str] = []
    ordered = sorted(all_songs, key=lambda s: int(s.get("song_id") or 0))

    titles = [str(s.get("title") or "") for s in ordered]
    if len(titles) != len(set(titles)):
        errors.append("duplicate titles in library")

    themes = [str(s.get("theme") or "") for s in ordered]
    if rules.get("no_adjacent_same_theme"):
        for i in range(len(themes) - 1):
            if themes[i] and themes[i] == themes[i + 1]:
                sid_a = ordered[i].get("song_id")
                sid_b = ordered[i + 1].get("song_id")
                errors.append(f"adjacent duplicate theme {themes[i]} at songs {sid_a}-{sid_b}")

    choruses = [" ".join(s.get("lyrics", {}).get("chorus") or []) for s in ordered]
    for i in range(len(choruses)):
        for j in range(i + 1, len(choruses)):
            if _norm(choruses[i]) == _norm(choruses[j]):
                errors.append(f"duplicate chorus between songs {ordered[i].get('song_id')} and {ordered[j].get('song_id')}")

    return errors


def build_catalog_from_batches(batch_paths: list[Path]) -> list[dict[str, Any]]:
    catalog: list[dict[str, Any]] = []
    all_songs: list[dict[str, Any]] = []
    parsed: list[tuple[str, list[dict[str, Any]]]] = []
    for path in sorted(batch_paths):
        batch_id, songs = load_batch_file(path)
        errs = validate_batch(songs)
        if errs:
            raise ValueError(f"{path.name}: " + "; ".join(errs))
        parsed.append((batch_id, songs))
        all_songs.extend(songs)

    lib_errs = validate_library(all_songs)
    if lib_errs:
        raise ValueError("library: " + "; ".join(lib_errs))

    for batch_id, songs in parsed:
        catalog.append(build_album_entry(batch_id, songs))
    return catalog


def build_manifest(catalog: list[dict[str, Any]], *, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    library_root = Path(str(cfg.get("library_root") or "")).expanduser()
    batches: list[dict[str, Any]] = []
    total_songs = 0
    for album in catalog:
        batch_id = str(album.get("source_batch_id") or "")
        vol = volume_index_from_batch_id(batch_id)
        variants = album.get("prompt_variants") or []
        total_songs += len(variants)
        batches.append(
            {
                "batch_id": batch_id,
                "volume": vol,
                "category": album.get("category"),
                "song_count": len(variants),
                "status": "lyrics_ready",
                "source_json": f"batches/{batch_id}.json",
                "audio_dir": f"{category_for_volume(vol, cfg=cfg)}",
            }
        )

    return {
        "series_id": cfg.get("series_id"),
        "series_title": cfg.get("series_title"),
        "parent_channel_id": cfg.get("parent_channel_id"),
        "version": 1,
        "target_library_size": cfg.get("target_library_size"),
        "total_songs_catalogued": total_songs,
        "audio_root": cfg.get("audio_root"),
        "audio_root_fallback": cfg.get("audio_root_fallback"),
        "catalog_json": cfg.get("catalog_json"),
        "batches": batches,
        "updated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
    }
