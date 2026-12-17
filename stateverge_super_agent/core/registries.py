"""Registry bootstrap — empty-allowed JSON registries + model call lineage log."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from stateverge_super_agent.core.paths import MEMORY_DIR
from stateverge_super_agent.schemas.agent_genome import AGENT_GENOME_REQUIRED_FIELDS

REGISTRY_FILES = {
    "agent_registry.json": {
        "version": "0.1.0",
        "agents": [],
        "genome_required_fields": AGENT_GENOME_REQUIRED_FIELDS,
        "notes": "Empty at Step 1. AUTO_SPAWN_ENABLED=false.",
    },
    "opportunity_registry.json": {
        "version": "0.1.0",
        "opportunities": [],
        "notes": "Empty at Step 1.",
    },
    "capability_registry.json": {
        "version": "0.1.0",
        "capabilities": [],
        "notes": "Empty at Step 1.",
    },
    "experiment_registry.json": {
        "version": "0.1.0",
        "experiments": [],
        "notes": "Empty at Step 1.",
    },
    "evidence_registry.json": {
        "version": "0.1.0",
        "evidence": [],
        "notes": "Empty at Step 1.",
    },
}


def ensure_registries() -> dict[str, Path]:
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    created: dict[str, Path] = {}
    for name, payload in REGISTRY_FILES.items():
        path = MEMORY_DIR / name
        if not path.exists():
            path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        created[name] = path
    model_calls = MEMORY_DIR / "model_calls.jsonl"
    if not model_calls.exists():
        model_calls.write_text("", encoding="utf-8")
    created["model_calls.jsonl"] = model_calls
    return created


def load_registry(name: str) -> dict[str, Any]:
    path = MEMORY_DIR / name
    with path.open(encoding="utf-8") as f:
        return json.load(f)
