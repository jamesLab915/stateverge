"""AGENT_GENOME schema — definition only in Step 1 (no spawn)."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

AGENT_GENOME_REQUIRED_FIELDS = [
    "agent_id",
    "parent_agent_id",
    "generation",
    "species",
    "mission",
    "birth_reason",
    "inputs",
    "outputs",
    "tools",
    "strategy",
    "budget",
    "success_metrics",
    "kill_metrics",
    "mutation_history",
    "children",
    "status",
    "created_at",
    "updated_at",
]

AGENT_GENOME_TEMPLATE: dict[str, Any] = {
    "agent_id": "",
    "parent_agent_id": None,
    "generation": 0,
    "species": "",
    "mission": "",
    "birth_reason": "",
    "inputs": [],
    "outputs": [],
    "tools": [],
    "strategy": {},
    "budget": 0.0,
    "success_metrics": [],
    "kill_metrics": [],
    "mutation_history": [],
    "children": [],
    "status": "template",
    "created_at": "",
    "updated_at": "",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def empty_genome(**overrides: Any) -> dict[str, Any]:
    genome = deepcopy(AGENT_GENOME_TEMPLATE)
    now = utc_now_iso()
    genome["created_at"] = now
    genome["updated_at"] = now
    genome.update(overrides)
    return genome


def validate_genome(genome: dict[str, Any]) -> list[str]:
    missing = [f for f in AGENT_GENOME_REQUIRED_FIELDS if f not in genome]
    return missing
