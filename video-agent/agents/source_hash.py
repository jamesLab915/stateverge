"""Fast source fingerprint — size + mtime + first 10MB MD5."""

from __future__ import annotations

import hashlib
from pathlib import Path

HEAD_BYTES = 10 * 1024 * 1024


def compute_source_hash(path: Path) -> str:
    """
    Combine file size, mtime, and MD5 of first 10MB.
    Avoids full-file hashing for large videos.
    """
    stat = path.stat()
    size = stat.st_size
    mtime = stat.st_mtime

    md5 = hashlib.md5()
    with path.open("rb") as fh:
        remaining = min(size, HEAD_BYTES)
        while remaining > 0:
            chunk = fh.read(min(65536, remaining))
            if not chunk:
                break
            md5.update(chunk)
            remaining -= len(chunk)

    return f"{size}:{mtime:.6f}:{md5.hexdigest()}"
