"""Editor V2 config + path helpers (NAS-aware via config, not hardcoding)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from stateverge.autonomous.config import repo_root


def load_editor_config(path: Path | None = None) -> dict[str, Any]:
    p = path or (repo_root() / "config" / "editor_v2.yaml")
    if not p.is_file():
        return {"version": "editor_v2", "model_version": "editor_v2_heuristic_1"}
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def artifacts_dir(asset_id: str, cfg: dict[str, Any] | None = None) -> Path:
    cfg = cfg or load_editor_config()
    root = repo_root() / str((cfg.get("paths") or {}).get("artifacts_root") or "artifacts/editor_v2")
    d = root / asset_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def db_path(cfg: dict[str, Any] | None = None) -> Path:
    cfg = cfg or load_editor_config()
    p = repo_root() / str((cfg.get("paths") or {}).get("db_path") or "data/editor_v2/db/editor_v2.sqlite")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p
