"""Validate sidecar and library lyrics files."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from agents.lyrics_loader import LYRICS_EXTS

SUPPORTED_FORMATS = {ext.lstrip(".") for ext in LYRICS_EXTS}
MIN_LINES = 2


def _count_content_lines(content: str, fmt: str) -> int:
    lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
    if fmt == "srt":
        blocks = [b for b in content.split("\n\n") if b.strip()]
        return len(blocks)
    if fmt == "lrc":
        return sum(1 for ln in lines if ln.startswith("[") or "[" in ln)
    return len(lines)


def validate_lyrics_file(path: Path) -> dict[str, Any]:
    """Return {valid, warnings, errors, format, line_count}."""
    p = path.expanduser().resolve()
    warnings: list[str] = []
    errors: list[str] = []

    if not p.is_file():
        return {
            "valid": False,
            "warnings": warnings,
            "errors": ["file does not exist"],
            "format": None,
            "line_count": 0,
            "path": str(p),
        }

    fmt = p.suffix.lower().lstrip(".")
    if fmt not in SUPPORTED_FORMATS:
        errors.append(f"unsupported format: .{fmt or 'unknown'}")
        return {
            "valid": False,
            "warnings": warnings,
            "errors": errors,
            "format": fmt or None,
            "line_count": 0,
            "path": str(p),
        }

    try:
        content = p.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        errors.append("not UTF-8 readable")
        return {
            "valid": False,
            "warnings": warnings,
            "errors": errors,
            "format": fmt,
            "line_count": 0,
            "path": str(p),
        }
    except OSError as exc:
        errors.append(str(exc))
        return {
            "valid": False,
            "warnings": warnings,
            "errors": errors,
            "format": fmt,
            "line_count": 0,
            "path": str(p),
        }

    if not content.strip():
        errors.append("file is empty")
        return {
            "valid": False,
            "warnings": warnings,
            "errors": errors,
            "format": fmt,
            "line_count": 0,
            "path": str(p),
        }

    line_count = _count_content_lines(content, fmt)
    if line_count < MIN_LINES:
        errors.append(f"minimum {MIN_LINES} lines required (found {line_count})")

    if fmt == "txt" and line_count < MIN_LINES:
        pass  # already in errors
    elif fmt in ("srt", "lrc") and line_count == 0:
        errors.append("no timed lyric cues found")

    if len(content) > 500_000:
        warnings.append("file is very large (>500KB)")

    return {
        "valid": not errors,
        "warnings": warnings,
        "errors": errors,
        "format": fmt,
        "line_count": line_count,
        "path": str(p),
    }
