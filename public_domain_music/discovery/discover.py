"""Discovery — load and scan public domain Chinese music candidates."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from public_domain_music.config import DISCOVERY_DIR, SOURCES_DIR


def load_seed_candidates() -> list[dict[str, Any]]:
    path = DISCOVERY_DIR / "seed_candidates.json"
    return json.loads(path.read_text(encoding="utf-8"))


def save_discovery_snapshot(candidates: list[dict[str, Any]]) -> Path:
    SOURCES_DIR.mkdir(parents=True, exist_ok=True)
    out = SOURCES_DIR / "discovery_snapshot.json"
    out.write_text(json.dumps(candidates, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def discover_candidates() -> list[dict[str, Any]]:
    """V1: curated seed + metadata from documented folk/historical sources."""
    candidates = load_seed_candidates()
    save_discovery_snapshot(candidates)
    return candidates
