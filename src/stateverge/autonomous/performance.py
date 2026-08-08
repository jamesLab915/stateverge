"""Performance normalization — compare like-with-like; never fake metrics."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any


UNAVAILABLE = "UNAVAILABLE"


def normalize_outcome(row: dict[str, Any], *, cohort_stats: dict[str, Any] | None = None) -> dict[str, Any]:
    """Produce a comparable score for one outcome row."""
    views = row.get("views_7d")
    ctr = row.get("ctr")
    retention = row.get("retention")
    content_class = str(row.get("content_class") or row.get("category") or "unknown")

    # Weighted score prefers watch-quality proxies over raw views
    parts: list[tuple[str, float, float]] = []  # name, value, weight
    if retention is not None:
        parts.append(("retention", float(retention), 0.45))
    if ctr is not None:
        parts.append(("ctr", float(ctr), 0.25))
    if views is not None:
        # log-ish squash
        v = float(views)
        parts.append(("views_norm", min(1.0, v / 500.0), 0.30))

    if not parts:
        return {
            "content_class": content_class,
            "reward": None,
            "reward_status": UNAVAILABLE,
            "components": {},
            "note": "no_metrics",
        }

    wsum = sum(w for _, _, w in parts)
    reward = sum(val * w for _, val, w in parts) / max(wsum, 1e-9)
    vs_cohort = None
    if cohort_stats and content_class in cohort_stats:
        base = float(cohort_stats[content_class].get("mean_reward") or 0)
        if base > 0:
            vs_cohort = (reward - base) / base

    return {
        "content_class": content_class,
        "reward": round(reward, 4),
        "reward_status": "ok",
        "vs_cohort": None if vs_cohort is None else round(vs_cohort, 4),
        "components": {n: round(v, 4) for n, v, _ in parts},
        "impressions_ctr_source": "studio_csv_or_api" if ctr is not None else UNAVAILABLE,
    }


def cohort_means(outcomes: list[dict[str, Any]]) -> dict[str, Any]:
    by: dict[str, list[float]] = defaultdict(list)
    for o in outcomes:
        n = normalize_outcome(o)
        if n.get("reward") is None:
            continue
        by[str(n["content_class"])].append(float(n["reward"]))
    out: dict[str, Any] = {}
    for k, vals in by.items():
        out[k] = {
            "n": len(vals),
            "mean_reward": sum(vals) / len(vals),
        }
    return out


def load_outcomes(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def learning_report(outcomes_path: Path) -> dict[str, Any]:
    outcomes = load_outcomes(outcomes_path)
    cohorts = cohort_means(outcomes)
    labels = {"good": 0, "meh": 0, "bad": 0}
    for o in outcomes:
        lab = str(o.get("label") or "meh")
        labels[lab] = labels.get(lab, 0) + 1

    observations: list[str] = []
    ranked = sorted(cohorts.items(), key=lambda kv: kv[1]["mean_reward"], reverse=True)
    if len(ranked) >= 2 and ranked[0][1]["n"] >= 3:
        best, worst = ranked[0], ranked[-1]
        lift = (best[1]["mean_reward"] - worst[1]["mean_reward"]) / max(worst[1]["mean_reward"], 1e-6)
        observations.append(
            f"{best[0]} cohort mean_reward ahead of {worst[0]} by {lift:.0%} "
            f"(n_best={best[1]['n']}, n_worst={worst[1]['n']})"
        )
    if sum(labels.values()) < 8:
        observations.append("Cold start: sample size insufficient for Level-3 strategy update")

    return {
        "n_outcomes": len(outcomes),
        "labels": labels,
        "cohorts": cohorts,
        "observations": observations,
        "level": 1 if len(outcomes) < 8 else 2,
    }
