"""Trend Drive MV — rich on-screen titles from style briefs + research."""

from __future__ import annotations

import random
from pathlib import Path
from typing import Any

from agents.trend_drive.style_brief import list_style_briefs, load_style_brief


def _brief_for_music(music_path: Path) -> dict[str, Any] | None:
    parent = music_path.parent.name.lower()
    if not parent.startswith("trend_"):
        return None
    brief_id = parent.replace("trend_", "", 1)
    for p in list_style_briefs():
        b = load_style_brief(p)
        if str(b.get("id") or "").lower() == brief_id:
            return b
        if str(b.get("category") or "").lower() == parent:
            return b
    return None


def _friendly_track_title(brief: dict[str, Any], music_path: Path, *, rng: random.Random) -> str:
    templates = brief.get("mv_title_templates") or []
    if templates:
        tpl = rng.choice(templates)
        # Strip duration placeholder for on-screen (YouTube handles that in upload title)
        return tpl.replace("{duration}", "").replace("  ", " ").strip(" ·|-")[:72]
    genre = str(brief.get("genre") or brief.get("id") or "Night Drive").strip()
    return genre.title()[:72]


def _info_subtitle(brief: dict[str, Any], cfg: dict[str, Any]) -> str:
    genre = str(brief.get("genre") or "").strip()
    bpm = brief.get("bpm_range")
    bpm_s = ""
    if isinstance(bpm, list) and len(bpm) >= 2:
        bpm_s = f"{int(bpm[0])}–{int(bpm[1])} BPM"
    elif isinstance(bpm, list) and bpm:
        bpm_s = f"{int(bpm[0])} BPM"
    parts = [p for p in (genre, bpm_s, "Instrumental", "Ferry & Skyline", "NYC") if p]
    channel = str(cfg.get("channel_name") or "Trend Drive MV")
    tagline = str(cfg.get("tagline") or "")
    line = " · ".join(parts[:4])
    if tagline and len(line) < 60:
        return f"{line} · {channel}"
    return line


def is_trend_drive_music(music_path: Path, cfg: dict[str, Any]) -> bool:
    music_root = str(cfg.get("music_dir") or "")
    if music_root and music_root in str(music_path):
        return True
    return _brief_for_music(music_path) is not None


def resolve_trend_drive_display(
    music_path: Path,
    cfg: dict[str, Any],
    *,
    rng: random.Random | None = None,
) -> dict[str, str] | None:
    """Return song_title + title_subtitle for opening title card."""
    brief = _brief_for_music(music_path)
    if not brief:
        return None
    r = rng or random.Random()
    return {
        "song_title": _friendly_track_title(brief, music_path, rng=r),
        "title_subtitle": _info_subtitle(brief, cfg),
        "brief_id": str(brief.get("id") or ""),
        "genre": str(brief.get("genre") or ""),
    }
