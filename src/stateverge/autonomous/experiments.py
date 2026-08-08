"""Exploration vs exploitation — controlled single-variable experiments."""

from __future__ import annotations

import json
import random
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from stateverge.autonomous.strategy_memory import StrategyMemory

# Single-factor experiment templates (never mutate 10 vars at once)
TEMPLATES: list[dict[str, Any]] = [
    {
        "name": "opening_landmark_first",
        "hypothesis": "Landmark-first opening improves early retention for Night Manhattan",
        "variable": "opening_strategy",
        "treatment": "landmark_first",
        "control": "strong_scene_first",
        "applies_to_classes": ["night_manhattan", "manhattan_drive"],
    },
    {
        "name": "title_atmosphere_first",
        "hypothesis": "ATMOSPHERE_FIRST titles improve CTR vs LOCATION_FIRST on relaxing drives",
        "variable": "title_family",
        "treatment": "ATMOSPHERE_FIRST",
        "control": "LOCATION_FIRST",
        "applies_to_classes": ["manhattan_drive", "night_manhattan", "rain_drive"],
    },
    {
        "name": "thumb_skyline",
        "hypothesis": "Skyline thumbnails outperform generic street frames",
        "variable": "thumbnail_strategy",
        "treatment": "skyline_hero",
        "control": "landmark_or_skyline",
        "applies_to_classes": ["manhattan_drive", "night_manhattan", "highway_drive"],
    },
]


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def maybe_assign_experiment(
    *,
    memory: StrategyMemory,
    content_class: str,
    strategy: dict[str, Any],
    rng: random.Random | None = None,
) -> dict[str, Any] | None:
    """With exploration_rate, assign one active experiment arm. Returns assignment or None."""
    rng = rng or random.Random()
    rate = float(strategy.get("exploration_rate") or 0.15)
    if rng.random() >= rate:
        return None
    candidates = [t for t in TEMPLATES if content_class in (t.get("applies_to_classes") or [])]
    if not candidates:
        candidates = list(TEMPLATES)
    tmpl = rng.choice(candidates)
    eid = f"exp_{uuid.uuid4().hex[:10]}"
    arm = "treatment" if rng.random() < 0.5 else "control"
    value = tmpl["treatment"] if arm == "treatment" else tmpl["control"]
    assignment = {
        "experiment_id": eid,
        "name": tmpl["name"],
        "hypothesis": tmpl["hypothesis"],
        "variable": tmpl["variable"],
        "arm": arm,
        "value": value,
        "content_class": content_class,
        "status": "active",
        "assigned_at": _utc(),
    }
    row = {**assignment, "ts": _utc()}
    with memory.experiments_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    memory.append_hypothesis(str(tmpl["hypothesis"]), status="testing")
    return assignment


def apply_assignment_to_decision(decision: dict[str, Any], assignment: dict[str, Any] | None) -> dict[str, Any]:
    if not assignment:
        return decision
    out = dict(decision)
    var = assignment["variable"]
    out[var] = assignment["value"]
    out["experiment_id"] = assignment["experiment_id"]
    d = dict(out.get("decision") or {})
    d["experiment"] = {
        "id": assignment["experiment_id"],
        "name": assignment["name"],
        "arm": assignment["arm"],
        "variable": var,
        "value": assignment["value"],
    }
    out["decision"] = d
    return out


def active_experiments_summary(memory: StrategyMemory, *, limit: int = 20) -> list[dict[str, Any]]:
    if not memory.experiments_path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in memory.experiments_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows[-limit:]
