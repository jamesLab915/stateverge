"""Config loading — all weights/limits/routes come from configs/, never hardcoded business defaults."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from stateverge_super_agent.core.paths import CONFIGS_DIR


def load_json(name: str) -> dict[str, Any]:
    path = CONFIGS_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Missing config: {path}")
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError(f"Config must be object: {path}")
    return data


def load_all_core_configs() -> dict[str, dict[str, Any]]:
    names = [
        "super_agent.json",
        "model_router.json",
        "budget.json",
        "agent_population.json",
        "sources.json",
        "limits.json",
        "scoring_weights.json",
        "evidence_quality.json",
        "capability_taxonomy.json",
    ]
    return {n: load_json(n) for n in names}
