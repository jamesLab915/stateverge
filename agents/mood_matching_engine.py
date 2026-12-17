"""Match scored footage to StateVerge Light music personas."""
from __future__ import annotations

import random
from pathlib import Path
from typing import Any


PERSONA_TAG_RULES: dict[str, list[str]] = {
    "stateverge_signature": ["skyline", "night", "manhattan", "hoboken"],
    "manhattan_night_drive": ["manhattan", "night", "skyline", "driving"],
    "ocean_healing": ["ocean", "ferry", "hawaii", "waterfront"],
    "faith_inspired": ["sunrise", "sunset", "ocean", "skyline"],
    "cinematic_power_pop": ["manhattan", "skyline", "night", "driving"],
    "rainy_window": ["night", "city", "window", "slow"],
    "nyc_sunrise": ["sunrise", "manhattan", "skyline", "waterfront"],
    "ferry_journey": ["ferry", "ocean", "waterfront", "skyline"],
    "city_lights_worship": ["city_lights", "skyline", "night", "hoboken"],
    "quiet_piano_instrumental": ["ocean", "night", "skyline", "slow"],
}

CATEGORY_TO_PERSONA: dict[str, str] = {
    "sv_light_signature": "stateverge_signature",
    "sv_light_manhattan_night": "manhattan_night_drive",
    "sv_light_ocean_healing": "ocean_healing",
    "sv_light_faith_inspired": "faith_inspired",
    "sv_light_cinematic_power": "cinematic_power_pop",
    "sv_light_rainy_window": "rainy_window",
    "sv_light_nyc_sunrise": "nyc_sunrise",
    "sv_light_ferry_journey": "ferry_journey",
    "sv_light_city_lights_worship": "city_lights_worship",
    "sv_light_piano_instrumental": "quiet_piano_instrumental",
}


def infer_persona(music_path: Path) -> str:
    blob = str(music_path).lower()
    for cat, persona in CATEGORY_TO_PERSONA.items():
        if cat in blob:
            return persona
    for persona in PERSONA_TAG_RULES:
        key = persona.replace("_", "")
        if key in blob.replace("_", "").replace("-", ""):
            return persona
    return "stateverge_signature"


def infer_persona_from_album_dir(music_dir: Path) -> str:
    for part in music_dir.parts:
        if part in CATEGORY_TO_PERSONA:
            return CATEGORY_TO_PERSONA[part]
    return "stateverge_signature"


def _tag_overlap_score(material: dict[str, Any], wanted_tags: list[str]) -> tuple[int, list[str]]:
    mat_tags = set(material.get("tags") or [])
    matched = [t for t in wanted_tags if t in mat_tags]
    score = int(material.get("score") or 0) + len(matched) * 8
    return score, matched


def rank_materials_for_persona(
    materials: list[dict[str, Any]],
    persona: str,
    *,
    min_count: int = 3,
) -> list[dict[str, Any]]:
    wanted = PERSONA_TAG_RULES.get(persona, PERSONA_TAG_RULES["stateverge_signature"])
    ranked: list[dict[str, Any]] = []
    for m in materials:
        overlap, matched = _tag_overlap_score(m, wanted)
        entry = dict(m)
        entry["match_score"] = overlap
        entry["matched_tags"] = matched
        entry["match_reason"] = (
            f"persona={persona} tags={matched} base_score={m.get('score')}"
            if matched
            else f"fallback high-score preset={m.get('preset')}"
        )
        ranked.append(entry)
    ranked.sort(key=lambda x: (-int(x.get("match_score") or 0), -float(x.get("duration") or 0)))

    primary = [r for r in ranked if r.get("matched_tags")]
    if len(primary) >= min_count:
        return primary
    return ranked


def pick_materials_for_duration(
    ranked: list[dict[str, Any]],
    target_duration: float,
    *,
    rng: random.Random,
    max_clips: int = 24,
) -> tuple[list[Path], list[dict[str, Any]]]:
    if not ranked:
        return [], []
    pool = list(ranked)
    rng.shuffle(pool)
    picked_meta: list[dict[str, Any]] = []
    picked_paths: list[Path] = []
    total = 0.0
    idx = 0
    while total < target_duration + 2.0 and len(picked_paths) < max_clips:
        item = pool[idx % len(pool)]
        path = Path(str(item["path"]))
        picked_paths.append(path)
        picked_meta.append(item)
        total += float(item.get("duration") or 0.0)
        idx += 1
    return picked_paths, picked_meta


def match_for_music(
    music_path: Path,
    cfg: dict[str, Any],
    *,
    target_duration: float,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    from agents.material_scoring_engine import get_scored_materials

    r = rng or random.Random()
    persona = infer_persona(music_path)
    materials = get_scored_materials(cfg)
    ranked = rank_materials_for_persona(materials, persona)
    paths, meta = pick_materials_for_duration(ranked, target_duration, rng=r)
    return {
        "persona": persona,
        "music_file": str(music_path),
        "wanted_tags": PERSONA_TAG_RULES.get(persona, []),
        "selected_materials": meta[:12],
        "selected_paths": [str(p) for p in paths],
        "match_count": len(paths),
    }


def match_for_persona(
    persona: str,
    cfg: dict[str, Any],
    *,
    target_duration: float,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    from agents.material_scoring_engine import get_scored_materials

    r = rng or random.Random()
    materials = get_scored_materials(cfg)
    ranked = rank_materials_for_persona(materials, persona)
    paths, meta = pick_materials_for_duration(ranked, target_duration, rng=r)
    return {
        "persona": persona,
        "wanted_tags": PERSONA_TAG_RULES.get(persona, []),
        "selected_materials": meta[:12],
        "selected_paths": [str(p) for p in paths],
        "match_count": len(paths),
    }
