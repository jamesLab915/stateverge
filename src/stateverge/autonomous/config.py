"""Load autonomous config."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parents[3]
DEFAULT_CFG = _REPO / "config" / "autonomous" / "autonomous_v1.json"


def repo_root() -> Path:
    return _REPO


def load_config(path: Path | None = None) -> dict[str, Any]:
    p = path or DEFAULT_CFG
    return json.loads(Path(p).read_text(encoding="utf-8"))


def resolve_path(rel: str | Path, root: Path | None = None) -> Path:
    p = Path(rel)
    if p.is_absolute():
        return p
    return (root or _REPO) / p
