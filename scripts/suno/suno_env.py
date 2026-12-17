"""Suno execution defaults — UI submit + UI download (not API generate)."""
from __future__ import annotations

import os
from pathlib import Path

# config/suno_execution.yaml documents the same policy for operators.
DEFAULT_UI_ONLY = True
DEFAULT_HEADLESS = False
DEFAULT_PREFER_API_DOWNLOAD = False


def env_flag(name: str, *, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None or not str(raw).strip():
        return default
    return str(raw).strip().lower() in ("1", "true", "yes", "on")


def apply_ui_defaults() -> None:
    """Set process env unless caller already overrode."""
    if DEFAULT_UI_ONLY:
        os.environ.setdefault("SUNO_UI_ONLY", "1")
    if not DEFAULT_HEADLESS:
        os.environ.setdefault("SUNO_HEADLESS", "0")
    if not DEFAULT_PREFER_API_DOWNLOAD:
        os.environ.setdefault("SUNO_PREFER_API_DOWNLOAD", "0")


def suno_batch_cmd(
    *,
    prompts_file: Path,
    library_root: Path,
    repo_root: Path | None = None,
    extra: list[str] | None = None,
) -> list[str]:
    import sys

    apply_ui_defaults()
    root = repo_root or Path(__file__).resolve().parents[2]
    py = root / "scripts" / "suno" / "suno_batch_auto.py"
    cmd = [
        sys.executable,
        str(py),
        "--prompts-file",
        str(prompts_file),
        "--library-root",
        str(library_root),
        "--no-wait-enter",
    ]
    if extra:
        cmd.extend(extra)
    return cmd
