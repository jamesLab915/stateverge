"""FAILURE_DNA — learn why experiments underperformed."""

from __future__ import annotations

from typing import Any

from agents.music_label_agent.memory import _append_jsonl


def infer_failure_pattern(
    *,
    perf: dict[str, Any],
    row: dict[str, Any],
    scorecard: dict[str, Any] | None = None,
) -> str:
    fmt = str(row.get("format") or "long")
    uplift = float(perf.get("uplift_vs_baseline") or 0)
    components = perf.get("components") or {}
    sc_dims = (scorecard or {}).get("dimensions") or {}

    if sc_dims.get("hook_strength", 1) < 0.45:
        return "weak_hook"
    if sc_dims.get("intro_strength", 1) < 0.45:
        return "weak_intro"
    if sc_dims.get("visual_matchability", 1) < 0.45:
        return "visual_mismatch"

    ctr = components.get("ctr", 0)
    retention = components.get("avg_pct_viewed") or components.get("avg_view_duration", 0)
    if ctr and ctr > 0.15 and retention < 0.2:
        return "good_CTR_bad_retention"
    if ctr and ctr < 0.05 and retention > 0.3:
        return "bad_CTR_good_retention"
    if fmt == "short" and uplift < 0 and float(row.get("duration_sec") or 0) > 45:
        return "strong_short_weak_long"
    if perf.get("confidence") == "LOW":
        return "insufficient_impressions"
    if uplift < 0:
        return "wrong_audience"
    return "underperformed_baseline"


def record_failure_dna(
    *,
    experiment_id: str,
    production_lineage_id: str,
    song_id: str,
    strategy_id: str,
    pattern: str,
    perf: dict[str, Any],
    evidence: dict[str, Any] | None = None,
) -> dict[str, Any]:
    row = {
        "experiment_id": experiment_id,
        "production_lineage_id": production_lineage_id,
        "song_id": song_id,
        "strategy_id": strategy_id,
        "pattern": pattern,
        "performance": perf,
        "evidence": evidence or {},
    }
    _append_jsonl("failure_dna.jsonl", row)
    return row
