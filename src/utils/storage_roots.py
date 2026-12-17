"""Single source of truth: STORAGE_ROOT / RAW_ROOT / WORK_ROOT / OUTPUT_ROOT.

Identity paths stay on the original SV_* volume strings so asset_id hashes and
SQLite / Scene DNA / geo sidecars keep matching. Physical media reads prefer
the NAS MASTER_IMPORT copies.

Never deletes source data.
"""

from __future__ import annotations

import os
from pathlib import Path

from utils.storage_paths import _effective, code_root, load_storage_map_from_file

_ROOTS_NAME = "storage_roots.env"

_DEFAULTS = {
    "STORAGE_ROOT": "/Volumes/Stateverge",
    "RAW_ROOT": "/Volumes/Stateverge/MASTER_IMPORT",
    "WORK_ROOT": "/Volumes/SV_CACHE",
    "OUTPUT_ROOT": "/Volumes/SV_TRANSFER",
    "NAS_FROM_8TB_M2": "/Volumes/Stateverge/MASTER_IMPORT/FROM_8TB_M2",
    "NAS_FROM_4TB_SSD_1": "/Volumes/Stateverge/MASTER_IMPORT/FROM_4TB_SSD_1",
    "NAS_FROM_4TB_SSD_2": "/Volumes/Stateverge/MASTER_IMPORT/FROM_4TB_SSD_2",
    "IDENTITY_SV_CACHE": "/Volumes/SV_CACHE",
    "IDENTITY_SV_BACKUP": "/Volumes/SV_BACKUP",
    "IDENTITY_SV_TRANSFER": "/Volumes/SV_TRANSFER",
}


def storage_roots_path() -> Path:
    return code_root() / "config" / _ROOTS_NAME


def load_storage_roots() -> dict[str, str]:
    file_map = load_storage_map_from_file(storage_roots_path())
    extra = load_storage_map_from_file()
    merged = {**_DEFAULTS, **extra, **file_map}
    out: dict[str, str] = {}
    for key, default in _DEFAULTS.items():
        out[key] = _effective(key, merged, default)
    return out


def get_storage_root() -> Path:
    return Path(load_storage_roots()["STORAGE_ROOT"]).expanduser()


def get_raw_root() -> Path:
    return Path(load_storage_roots()["RAW_ROOT"]).expanduser()


def get_work_root() -> Path:
    return Path(load_storage_roots()["WORK_ROOT"]).expanduser()


def get_output_root() -> Path:
    return Path(load_storage_roots()["OUTPUT_ROOT"]).expanduser()


def volume_aliases() -> list[tuple[str, str]]:
    """Pairs of (identity_prefix, nas_physical_prefix), longest-first."""
    r = load_storage_roots()
    pairs = [
        (r["IDENTITY_SV_CACHE"].rstrip("/"), r["NAS_FROM_8TB_M2"].rstrip("/")),
        (r["IDENTITY_SV_BACKUP"].rstrip("/"), r["NAS_FROM_4TB_SSD_1"].rstrip("/")),
        (r["IDENTITY_SV_TRANSFER"].rstrip("/"), r["NAS_FROM_4TB_SSD_2"].rstrip("/")),
    ]
    pairs.sort(key=lambda x: len(x[0]), reverse=True)
    return pairs


def _rewrite_prefix(path: Path, src_prefix: str, dst_prefix: str) -> Path | None:
    try:
        resolved = str(path)
    except Exception:
        resolved = str(path)
    raw = resolved.rstrip("/")
    if raw == src_prefix:
        return Path(dst_prefix)
    prefix = src_prefix + "/"
    if raw.startswith(prefix) or resolved.startswith(prefix):
        return Path(dst_prefix + raw[len(src_prefix) :])
    return None


def identity_path(path: Path | str) -> Path:
    """Map a NAS physical path back to the original SV_* identity path."""
    p = Path(path)
    s = str(p)
    for ident, nas in volume_aliases():
        mapped = _rewrite_prefix(p, nas, ident)
        if mapped is not None:
            return mapped
        # already identity
        if s == ident or s.startswith(ident + "/"):
            return p
    return p


def resolve_media_path(path: Path | str) -> Path:
    """Prefer NAS copy for reads; fall back to original identity path if needed."""
    p = Path(path)
    s = str(p)
    # Already a NAS path
    for ident, nas in volume_aliases():
        if s == nas or s.startswith(nas + "/"):
            return p if p.exists() else p
        mapped = _rewrite_prefix(p, ident, nas)
        if mapped is not None:
            if mapped.exists():
                return mapped
            if p.exists():
                return p
            return mapped
    return p


def raw_inbox_dirs() -> list[Path]:
    """Footage libraries to discover from (NAS copies)."""
    r = load_storage_roots()
    dirs = [
        Path(r["NAS_FROM_8TB_M2"]) / "DJI_素材库",
        Path(r["NAS_FROM_4TB_SSD_1"]) / "DJI_素材库",
    ]
    return dirs


def summarize_roots() -> dict[str, str]:
    r = load_storage_roots()
    r["STORAGE_ROOT_online"] = str(get_storage_root().is_dir())
    r["RAW_ROOT_online"] = str(get_raw_root().is_dir())
    r["WORK_ROOT_online"] = str(get_work_root().is_dir())
    r["OUTPUT_ROOT_online"] = str(get_output_root().is_dir())
    return r
