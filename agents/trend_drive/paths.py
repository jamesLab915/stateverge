"""HDD paths for Trend Drive MV (SV_BACKUP)."""

from __future__ import annotations

import os
from pathlib import Path

from agents.config_loader import CODE_ROOT

TREND_DRIVE_ROOT = Path(
    os.environ.get(
        "STATEVERGE_TREND_DRIVE_ROOT",
        "/Volumes/SV_BACKUP/trend_drive",
    )
).expanduser().resolve()

CONFIG_PATH = CODE_ROOT / "config" / "trend_drive_mv_channel.yaml"
REPO_STYLE_BRIEFS = CODE_ROOT / "config" / "trend_drive" / "style_briefs"


def trend_drive_paths() -> dict[str, Path]:
    root = TREND_DRIVE_ROOT
    return {
        "root": root,
        "suno": root / "suno",
        "renders": root / "renders",
        "thumbnails": root / "renders" / "thumbnails",
        "cache": root / "cache",
        "review": root / "review",
        "style_briefs": root / "style_briefs",
        "prompts": root / "prompts",
        "research": root / "research",
        "catalog": root / "catalog",
    }


def ensure_trend_drive_dirs() -> dict[str, Path]:
    paths = trend_drive_paths()
    for p in paths.values():
        p.mkdir(parents=True, exist_ok=True)
    return paths


def seed_style_briefs() -> list[Path]:
    """Copy repo briefs into HDD style_briefs/ (skip existing)."""
    paths = ensure_trend_drive_dirs()
    dest = paths["style_briefs"]
    copied: list[Path] = []
    if not REPO_STYLE_BRIEFS.is_dir():
        return copied
    for src in sorted(REPO_STYLE_BRIEFS.glob("*.json")):
        target = dest / src.name
        if target.is_file():
            continue
        target.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        copied.append(target)
    return copied
