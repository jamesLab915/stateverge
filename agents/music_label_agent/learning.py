"""GENERATION_LEARNING — post-round summary for memory retrieval."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def build_learning(
    *,
    strategy: dict[str, Any],
    scorecards: list[dict[str, Any]],
    winner: dict[str, Any] | None,
    rejected: list[dict[str, Any]],
    experiment_meta: dict[str, Any],
) -> dict[str, Any]:
    top = winner or {}
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "strategy_id": strategy.get("strategy_id"),
        "experiment_type": strategy.get("experiment_type"),
        "what_was_tested": {
            "genre": strategy.get("genre"),
            "subgenre": strategy.get("subgenre"),
            "bpm_target": strategy.get("bpm_target"),
            "visual_strategy": strategy.get("visual_strategy"),
            "candidate_count": len(scorecards),
        },
        "what_worked": {
            "winner_id": top.get("song_id"),
            "winner_title": top.get("song_title"),
            "composite_score": top.get("composite_score"),
        } if top else None,
        "what_failed": [
            {"song_id": r.get("song_id"), "reasons": r.get("reject_reasons"), "score": r.get("composite_score")}
            for r in rejected[:5]
        ],
        "unexpected_result": experiment_meta.get("unexpected_result"),
        "confidence_change": experiment_meta.get("confidence_change", 0),
        "next_recommendation": _next_recommendation(strategy, winner, rejected),
        "blocked_external_dependency": experiment_meta.get("blocked_external_dependency"),
    }


def _next_recommendation(
    strategy: dict[str, Any],
    winner: dict[str, Any] | None,
    rejected: list[dict[str, Any]],
) -> str:
    if not winner:
        return "Retry with EXPLORE mode and fewer candidates; check Suno/render deps"
    et = strategy.get("experiment_type")
    if et == "WILDCARD" and winner.get("composite_score", 0) > 0.65:
        return "Wildcard outperformed — schedule follow-up EXPLORE near wildcard traits"
    if et == "EXPLOIT":
        return "Extract WINNER_DNA abstract traits; next EXPLOIT with new originals"
    if len(rejected) > len([winner]) * 2:
        return "Tighten evaluation thresholds or shift budget toward EXPLOIT"
    return "Wait for YouTube 72h snapshot; compare normalized performance vs baseline"
