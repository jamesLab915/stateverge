"""Detect publish mood from music path, folder, and optional visual asset."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

MOOD_KEYWORDS: dict[str, int] = {
    "night": 18,
    "rain": 16,
    "ferry": 20,
    "manhattan": 22,
    "hoboken": 22,
    "skyline": 20,
    "sunset": 18,
    "morning": 16,
    "sunrise": 16,
    "hope": 14,
    "worship": 18,
    "calm": 14,
    "piano": 16,
    "city_lights": 18,
    "ocean": 16,
    "waterfront": 14,
    "healing": 12,
    "faith": 12,
    "driving": 10,
    "sleep": 10,
}

MOOD_ALIASES: dict[str, str] = {
    "city_lights": "city_lights",
    "citylights": "city_lights",
    "city": "calm",
    "window": "rain",
    "slow": "calm",
    "hawaii": "sunset",
    "brooklyn": "manhattan",
    "governors_island": "ferry",
}


def _blob(*paths: Path | str | None) -> str:
    parts: list[str] = []
    for p in paths:
        if p is None:
            continue
        path = Path(str(p))
        parts.append(path.name.lower())
        parts.append(path.parent.name.lower())
        parts.append(str(path).lower())
    text = " ".join(parts)
    return re.sub(r"[^\w]+", " ", text)


def _score_keywords(blob: str) -> list[tuple[str, int]]:
    hits: list[tuple[str, int]] = []
    for mood, weight in MOOD_KEYWORDS.items():
        key = mood.replace("_", " ")
        if mood in blob or key in blob:
            hits.append((mood, weight))
    for alias, canonical in MOOD_ALIASES.items():
        if alias in blob and canonical not in [h[0] for h in hits]:
            hits.append((canonical, MOOD_KEYWORDS.get(canonical, 10)))
    hits.sort(key=lambda x: -x[1])
    return hits


def detect_mood(
    music_file: Path,
    *,
    visual_path: Path | str | None = None,
) -> dict[str, Any]:
    """Return primary mood and 0-100 confidence score."""
    music = music_file.expanduser().resolve()
    blob = _blob(music, visual_path)
    hits = _score_keywords(blob)

    if not hits:
        return {"mood": "hope", "score": 40, "matched_keywords": [], "source": "default"}

    primary, weight = hits[0]
    bonus = min(30, (len(hits) - 1) * 5)
    if visual_path:
        vblob = _blob(visual_path)
        vhits = _score_keywords(vblob)
        if vhits and vhits[0][0] == primary:
            bonus += 15
        elif vhits:
            bonus += 5

    score = min(100, weight + bonus + 20)
    return {
        "mood": primary,
        "score": score,
        "matched_keywords": [h[0] for h in hits[:5]],
        "source": "keyword",
    }


def prefer_visuals_for_mood(
    materials: list[dict[str, Any]],
    mood: str,
) -> list[dict[str, Any]]:
    """Re-rank scored materials to prefer mood-aligned visuals."""
    mood_key = mood.lower().replace("_", " ")

    def rank(item: dict[str, Any]) -> tuple[int, int, float]:
        tags = [str(t).lower() for t in (item.get("tags") or [])]
        preset = str(item.get("preset") or "").lower()
        path = str(item.get("path") or "").lower()
        match = 0
        if mood in tags or mood.replace("_", " ") in path:
            match += 20
        if mood_key in path or mood_key in preset:
            match += 15
        for t in tags:
            if mood_key in t or t in mood_key:
                match += 8
        return (match, int(item.get("match_score") or item.get("score") or 0), float(item.get("duration") or 0))

    return sorted(materials, key=rank, reverse=True)
