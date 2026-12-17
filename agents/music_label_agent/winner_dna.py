"""WINNER_DNA — abstract characteristics from outperforming works."""

from __future__ import annotations

from typing import Any


def extract_winner_dna(
    *,
    song: dict[str, Any],
    scorecard: dict[str, Any],
    strategy: dict[str, Any],
    visual_match: dict[str, Any],
    qc: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Extract abstract traits — never melody/lyrics/recording."""
    axes = song.get("differentiation_axes") or {}
    return {
        "winner_id": song.get("song_id"),
        "song_title": song.get("song_title"),
        "abstract_genre": strategy.get("genre"),
        "abstract_subgenre": strategy.get("subgenre"),
        "bpm_band": axes.get("bpm_band") or strategy.get("bpm_target"),
        "vocal_profile": strategy.get("vocal_strategy"),
        "hook_timing_proxy": "early" if scorecard.get("dimensions", {}).get("hook_strength", 0) > 0.6 else "mid",
        "energy_shape": strategy.get("energy_shape"),
        "duration_sec": song.get("duration_sec") or scorecard.get("duration_sec"),
        "visual_pairing": visual_match.get("visual_strategy"),
        "driving_context": strategy.get("driving_context"),
        "experiment_type": strategy.get("experiment_type"),
        "composite_score": scorecard.get("composite_score"),
        "traffic_source": None,
        "audience_behavior": None,
        "note": "Abstract DNA only — do not clone melody, lyrics, or exact arrangement",
        "qc_ok": (qc or {}).get("ok"),
    }
