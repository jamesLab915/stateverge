"""READ-ONLY source safety — fail if any write could touch source media."""

from __future__ import annotations

from pathlib import Path
from typing import Any


ALLOWED_DERIVED_PREFIXES = (
    "data/geo/",
    "data/autonomous/",
    "data/cache/",
    "data/editor_v2/",
    "artifacts/editor_v2/",
)


class SourceSafetyError(RuntimeError):
    pass


def assert_derived_output(source: Path, output: Path, *, repo: Path) -> None:
    """Ensure output is not the source and lives under allowed derived roots."""
    try:
        src = source.resolve()
        out = output.resolve()
    except OSError as exc:
        raise SourceSafetyError(f"path_resolve_failed:{exc}") from exc
    if out == src:
        raise SourceSafetyError(f"FAIL_SAFE: output equals source: {out}")
    # never write into source parent if it's a media file sibling overwrite of same name
    if out.parent == src.parent and out.name == src.name:
        raise SourceSafetyError(f"FAIL_SAFE: would overwrite source name in place: {out}")
    try:
        rel = out.relative_to(repo.resolve())
    except ValueError as exc:
        raise SourceSafetyError(f"FAIL_SAFE: output outside repo: {out}") from exc
    rel_s = str(rel).replace("\\", "/")
    if not any(rel_s.startswith(p) for p in ALLOWED_DERIVED_PREFIXES):
        raise SourceSafetyError(f"FAIL_SAFE: output not under allowed derived roots: {rel_s}")


def fingerprint_source(path: Path) -> dict[str, Any]:
    """Capture size/mtime for immutability tests (no content mutation)."""
    st = path.stat()
    return {
        "path": str(path.resolve()),
        "size": int(st.st_size),
        "mtime_ns": int(st.st_mtime_ns),
    }


def assert_unchanged(before: dict[str, Any], path: Path) -> None:
    after = fingerprint_source(path)
    if before["size"] != after["size"] or before["mtime_ns"] != after["mtime_ns"]:
        raise SourceSafetyError(
            f"SOURCE_MODIFIED: {path} size {before['size']}→{after['size']} "
            f"mtime {before['mtime_ns']}→{after['mtime_ns']}"
        )
