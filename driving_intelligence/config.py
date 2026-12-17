"""Paths, config, source-read-only safety."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parents[1]
DEFAULT_CFG = _REPO / "config" / "driving_v3.json"

ALLOWED_WRITE_PREFIXES = (
    "data/driving_v3/",
    "outputs/driving_v3_mvp/",
    "artifacts/driving_v3/",
    "research/lfg_adapter/",
    "research/cutclaw/",
    "docs/",
)


class SourceSafetyError(RuntimeError):
    pass


def repo_root() -> Path:
    return _REPO


def load_config(path: Path | None = None) -> dict[str, Any]:
    p = path or DEFAULT_CFG
    if not p.is_file():
        return {"version": "driving_v3_mvp"}
    return json.loads(p.read_text(encoding="utf-8"))


def resolve_path(rel: str | Path, root: Path | None = None) -> Path:
    p = Path(rel)
    if p.is_absolute():
        return p
    return (root or _REPO) / p


def db_path(cfg: dict[str, Any] | None = None) -> Path:
    cfg = cfg or load_config()
    p = resolve_path(cfg.get("db_path") or "data/driving_v3/driving_memory.sqlite")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def cache_root(cfg: dict[str, Any] | None = None) -> Path:
    cfg = cfg or load_config()
    p = resolve_path(cfg.get("cache_root") or "data/driving_v3/cache")
    p.mkdir(parents=True, exist_ok=True)
    return p


def output_dir(cfg: dict[str, Any] | None = None) -> Path:
    cfg = cfg or load_config()
    p = resolve_path(cfg.get("output_dir") or "outputs/driving_v3_mvp")
    p.mkdir(parents=True, exist_ok=True)
    return p


def fingerprint_source(path: Path) -> dict[str, Any]:
    st = path.stat()
    return {
        "path": str(path.resolve()),
        "size": int(st.st_size),
        "mtime_ns": int(st.st_mtime_ns),
    }


def assert_unchanged(before: dict[str, Any], path: Path) -> None:
    after = fingerprint_source(path)
    if before["size"] != after["size"] or before["mtime_ns"] != after["mtime_ns"]:
        raise SourceSafetyError(f"SOURCE_MODIFIED: {path}")


def assert_derived_output(source: Path, output: Path) -> None:
    src = source.resolve()
    out = output.resolve()
    if out == src:
        raise SourceSafetyError(f"output equals source: {out}")
    if out.parent == src.parent:
        raise SourceSafetyError(f"refusing write next to source: {out}")
    try:
        rel = out.relative_to(_REPO.resolve())
    except ValueError as exc:
        # allow SV_CACHE deliverables only if explicitly under outputs alias — otherwise repo only
        raise SourceSafetyError(f"output outside repo: {out}") from exc
    rel_s = str(rel).replace("\\", "/")
    if not any(rel_s.startswith(p) for p in ALLOWED_WRITE_PREFIXES):
        raise SourceSafetyError(f"output not under allowed roots: {rel_s}")
