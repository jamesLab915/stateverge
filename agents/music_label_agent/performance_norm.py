"""Normalized performance, confidence, and winner detection."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from agents.config_loader import load_config
from agents.music_label_agent.memory import read_jsonl
from agents.music_label_agent.paths import CONFIG_PATH


def _cfg() -> dict[str, Any]:
    return load_config(CONFIG_PATH).get("performance") or {}


def performance_confidence(row: dict[str, Any]) -> str:
    """LOW / MEDIUM / HIGH based on sample size."""
    th = _cfg().get("confidence_thresholds") or {}
    imp = int(row.get("impressions") or row.get("views") or 0)
    views = int(row.get("views") or 0)
    low_imp = int(th.get("low_impressions") or 500)
    med_imp = int(th.get("medium_impressions") or 2000)
    low_views = int(th.get("low_views") or 100)

    if imp < low_imp and views < low_views:
        return "LOW"
    if imp < med_imp:
        return "MEDIUM"
    return "HIGH"


def normalized_performance_score(row: dict[str, Any], *, baseline: dict[str, Any] | None = None) -> dict[str, Any]:
    """Format-aware normalized score; weights from config."""
    fmt = str(row.get("format") or ("short" if float(row.get("duration_sec") or 0) <= 60 else "long")).lower()
    w = (_cfg().get("weights") or {}).get(fmt) or (_cfg().get("weights") or {}).get("long") or {}

    views = float(row.get("views") or 0)
    imp = float(row.get("impressions") or views or 1)
    ctr = float(row.get("ctr") or (views / imp if imp else 0))
    avd = float(row.get("average_view_duration") or 0)
    apv = float(row.get("average_percentage_viewed") or 0)
    wt = float(row.get("watch_time") or 0)
    subs = float(row.get("subscribers_gained") or 0)
    dur = float(row.get("duration_sec") or 60)

    parts: dict[str, float] = {}
    if fmt == "short":
        velocity = views / max(float(row.get("publish_age_hours") or 24), 1)
        parts["view_velocity"] = min(1.0, velocity / 500.0) * float(w.get("view_velocity", 0.35))
        parts["avg_pct_viewed"] = min(1.0, apv / 100.0 if apv > 1 else apv) * float(w.get("avg_pct_viewed", 0.30))
        parts["engagement"] = min(1.0, (float(row.get("likes") or 0) + subs * 5) / max(views, 1)) * float(
            w.get("engagement", 0.20)
        )
        parts["sub_conversion"] = min(1.0, subs / max(views, 1) * 100) * float(w.get("sub_conversion", 0.15))
    else:
        parts["ctr"] = min(1.0, ctr * 20) * float(w.get("ctr", 0.25))
        parts["avg_view_duration"] = min(1.0, avd / max(dur, 1)) * float(w.get("avg_view_duration", 0.25))
        parts["avg_pct_viewed"] = min(1.0, apv / 100.0 if apv > 1 else apv) * float(w.get("avg_pct_viewed", 0.25))
        parts["watch_time"] = min(1.0, wt / max(views * dur * 0.3, 1)) * float(w.get("watch_time", 0.15))
        parts["sub_conversion"] = min(1.0, subs / max(views, 1) * 100) * float(w.get("sub_conversion", 0.10))

    score = sum(parts.values())
    baseline_score = float((baseline or {}).get("mean_reward") or 0.5)
    uplift = (score - baseline_score) / max(baseline_score, 0.01)

    return {
        "format": fmt,
        "normalized_score": round(score, 4),
        "baseline_score": baseline_score,
        "uplift_vs_baseline": round(uplift, 4),
        "components": {k: round(v, 4) for k, v in parts.items()},
        "confidence": performance_confidence(row),
        "simulated": bool(row.get("simulated")),
    }


def detect_winner(
    perf: dict[str, Any],
    *,
    row: dict[str, Any],
) -> dict[str, Any]:
    """NO_WINNER / POSSIBLE_WINNER / CONFIRMED_WINNER."""
    th = _cfg().get("winner_thresholds") or {}
    conf = perf.get("confidence") or "LOW"
    uplift = float(perf.get("uplift_vs_baseline") or 0)
    score = float(perf.get("normalized_score") or 0)
    min_uplift = float(th.get("min_uplift") or 0.15)
    min_score = float(th.get("min_normalized_score") or 0.55)
    simulated = bool(row.get("simulated") or perf.get("simulated"))

    if simulated:
        return {
            "verdict": "NO_WINNER",
            "reason": "SIMULATED analytics cannot confirm winner",
            "performance": perf,
        }

    if conf == "LOW":
        return {"verdict": "NO_WINNER", "reason": "insufficient_sample", "performance": perf}

    if score >= min_score and uplift >= min_uplift:
        verdict = "CONFIRMED_WINNER" if conf == "HIGH" else "POSSIBLE_WINNER"
        return {"verdict": verdict, "reason": f"score={score} uplift={uplift}", "performance": perf}

    return {"verdict": "NO_WINNER", "reason": "below_threshold", "performance": perf}


def channel_baseline() -> dict[str, Any]:
    snaps = read_jsonl("youtube_snapshots.jsonl", limit=100)
    real = [s for s in snaps if not s.get("simulated")]
    if not real:
        return {"mean_reward": 0.5, "n": 0, "source": "default"}
    scores = [float(s.get("normalized_score") or 0.5) for s in real]
    return {"mean_reward": sum(scores) / len(scores), "n": len(scores), "source": "youtube_snapshots"}


def audience_performance_summary() -> dict[str, Any]:
    snaps = read_jsonl("youtube_snapshots.jsonl", limit=50)
    confirmed = read_jsonl("confirmed_winners.jsonl", limit=10)
    possible = read_jsonl("possible_winners.jsonl", limit=10)
    failures = read_jsonl("failure_dna.jsonl", limit=10)
    return {
        "snapshot_count": len(snaps),
        "confirmed_winners": len(confirmed),
        "possible_winners": len(possible),
        "failure_patterns": [f.get("pattern") for f in failures[:5]],
        "recent_snapshots": snaps[-3:],
    }
