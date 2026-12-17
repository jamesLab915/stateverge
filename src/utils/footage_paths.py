"""Canonical SV_CACHE footage roots for Shorts and MV pipelines."""

from __future__ import annotations

import os
from pathlib import Path

from utils.storage_paths import get_sv_cache, load_storage_map_from_file

try:
    from utils.storage_roots import raw_inbox_dirs
except Exception:  # pragma: no cover
    def raw_inbox_dirs():  # type: ignore
        return []

MV_FOOTAGE_DIRNAME = "ferry"
# Legacy flat pools (root-only scan). NYC Shorts default is DJI libs (recursive).
SHORTS_FOOTAGE_DIRNAMES = ("driving", "ferry")
_FLAT_SCAN_ROOT_NAMES = frozenset({*SHORTS_FOOTAGE_DIRNAMES, "iphone air", "素材2"})
_DEFAULT_DJI_SHORTS_DIRS = (
    "/Volumes/Stateverge/VIDEO_LIBRARY/nas_root/DJI_素材库",
    "/Volumes/Stateverge/VIDEO_LIBRARY/from_8tb/DJI_素材库",
    "/Volumes/Stateverge/VIDEO_LIBRARY/from_4tb_1/DJI_素材库",
)


def _split_paths(raw: str) -> list[str]:
    return [part.strip() for part in raw.replace(";", ",").split(",") if part.strip()]


def _resolve_roots(raw: str, *, default_dirnames: tuple[str, ...]) -> list[Path]:
    cache = get_sv_cache(verbose=False)
    if raw:
        roots = [Path(part).expanduser().resolve() for part in _split_paths(raw)]
    else:
        roots = [(cache / name).resolve() for name in default_dirnames]
    seen: list[Path] = []
    for root in roots:
        if root not in seen:
            seen.append(root)
    return seen


def _env_or_map(key: str) -> str:
    raw = os.environ.get(key, "").strip()
    if raw:
        return raw
    try:
        return (load_storage_map_from_file().get(key) or "").strip()
    except Exception:
        return ""


def mv_footage_root(*, verbose: bool = False) -> Path:
    """Landscape MV scan pool (default ``/Volumes/SV_CACHE/ferry``, root files only)."""
    _ = verbose
    override = _env_or_map("STATEVERGE_MV_FOOTAGE_ROOT")
    if override:
        return Path(override).expanduser().resolve()
    return get_sv_cache(verbose=verbose) / MV_FOOTAGE_DIRNAME


def mv_footage_roots(*, verbose: bool = False) -> list[Path]:
    """MV roots list (currently a single ferry pool)."""
    return [mv_footage_root(verbose=verbose)]


def shorts_footage_roots(*, verbose: bool = False) -> list[Path]:
    """Shorts scan pools — same DJI libraries as NYC long daily (recursive).

    Override with ``STATEVERGE_SHORTS_MATERIALS_DIRS``. Falls back to
    ``STATEVERGE_DJI_MATERIALS_DIRS``, then CACHE/BACKUP ``DJI_素材库``.
    """
    _ = verbose
    override = _env_or_map("STATEVERGE_SHORTS_MATERIALS_DIRS")
    if not override:
        override = _env_or_map("STATEVERGE_SHORTS_MATERIALS_DIR")
    if not override:
        override = _env_or_map("STATEVERGE_DJI_MATERIALS_DIRS")
    if not override:
        nas = [str(p) for p in raw_inbox_dirs() if p.is_dir()]
        if nas:
            override = ",".join(nas)
    if not override:
        override = ",".join(_DEFAULT_DJI_SHORTS_DIRS)
    return _resolve_roots(override, default_dirnames=())


def footage_root_only(root: Path) -> bool:
    try:
        name = root.resolve().name
    except OSError:
        name = root.name
    return name in _FLAT_SCAN_ROOT_NAMES
