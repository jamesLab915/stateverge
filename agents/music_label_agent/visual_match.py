"""MUSIC_VISUAL_MATCH — wrap mood/material scoring for song-driven footage selection."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from agents.material_scoring_engine import score_materials
from agents.mood_matching_engine import infer_persona, rank_materials_for_persona


VISUAL_TAG_MAP: dict[str, list[str]] = {
    "ferry_deck_night": ["ferry", "ocean", "waterfront", "skyline", "night"],
    "skyline_overlook": ["skyline", "manhattan", "night", "city_lights"],
    "rain_wet_asphalt": ["rain", "night", "city", "slow"],
    "bridge_lights": ["bridge", "skyline", "night", "driving"],
    "highway_fast": ["highway", "driving", "night"],
    "sunset_waterfront": ["sunset", "waterfront", "skyline", "ferry"],
    "tunnel_reverb": ["tunnel", "driving", "night"],
    "manhattan_slow_traffic": ["manhattan", "night", "skyline", "driving"],
}


def _persona_for_visual(visual_strategy: str) -> str:
    mapping = {
        "ferry_deck_night": "ferry_journey",
        "skyline_overlook": "stateverge_signature",
        "rain_wet_asphalt": "rainy_window",
        "bridge_lights": "manhattan_night_drive",
        "highway_fast": "manhattan_night_drive",
        "sunset_waterfront": "nyc_sunrise",
        "tunnel_reverb": "manhattan_night_drive",
        "manhattan_slow_traffic": "manhattan_night_drive",
    }
    return mapping.get(visual_strategy, "ferry_journey")


def match_visuals(
    *,
    song: dict[str, Any],
    strategy: dict[str, Any],
    cfg: dict[str, Any],
    top_k: int = 5,
) -> dict[str, Any]:
    """Return MUSIC_VISUAL_MATCH for one song."""
    visual_strategy = str(strategy.get("visual_strategy") or "ferry_deck_night")
    persona = _persona_for_visual(visual_strategy)
    wanted_tags = VISUAL_TAG_MAP.get(visual_strategy, VISUAL_TAG_MAP["ferry_deck_night"])

    raw = score_materials(cfg)
    materials = raw.get("materials") if isinstance(raw, dict) else raw
    if not isinstance(materials, list):
        materials = []
    ranked = rank_materials_for_persona(materials, persona, min_count=1)

    # Boost materials matching visual strategy tags
    for m in ranked:
        tags = set(m.get("tags") or [])
        extra = len(tags.intersection(wanted_tags)) * 10
        m["match_score"] = int(m.get("match_score") or 0) + extra
        if extra:
            m["match_reason"] = f"visual_strategy={visual_strategy} tag_overlap={list(tags.intersection(wanted_tags))}"

    ranked.sort(key=lambda x: int(x.get("match_score") or 0), reverse=True)
    picks = ranked[:top_k]

    energy = str(strategy.get("energy_shape") or "steady_groove")
    cut_density = "high" if "build" in energy or "throttle" in energy else "medium"

    return {
        "song_id": song.get("song_id"),
        "video_assets": [str(p.get("path") or "") for p in picks],
        "scene_ids": [Path(str(p.get("path") or "")).stem for p in picks],
        "match_score": round((picks[0].get("match_score") or 0) / 100.0, 3) if picks else 0.0,
        "match_reasons": [p.get("match_reason") for p in picks[:3]],
        "visual_arc": f"open {visual_strategy} → sustain → {energy} close",
        "cut_density_target": cut_density,
        "transition_strategy": "crossfade" if cut_density == "medium" else "hard_cut",
        "persona": persona,
        "visual_strategy": visual_strategy,
        "selected_materials": picks,
    }
