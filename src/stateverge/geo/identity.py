"""Stable asset identity — reuse autonomous asset_id_for (path-based)."""

from __future__ import annotations

import hashlib
from pathlib import Path

from stateverge.autonomous.media_probe import asset_id_for as autonomous_asset_id


def asset_id_for(path: Path) -> str:
    """Must match autonomous DB asset_id for the same source path."""
    return autonomous_asset_id(path)


def sha256_fast(path: Path, *, sample_bytes: int = 2_097_152) -> str:
    """Partial hash (head+tail) — never full-hash huge media by default."""
    h = hashlib.sha256()
    size = path.stat().st_size
    with path.open("rb") as fh:
        head = fh.read(sample_bytes)
        h.update(head)
        if size > sample_bytes * 2:
            fh.seek(max(0, size - sample_bytes))
            h.update(fh.read(sample_bytes))
        elif size > sample_bytes:
            h.update(fh.read())
    h.update(str(size).encode("utf-8"))
    return h.hexdigest()[:32]
