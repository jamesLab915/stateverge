"""Paths for Autonomous Music Label V2."""

from __future__ import annotations

import os
from pathlib import Path

from agents.config_loader import CODE_ROOT

REPORTS_DIR = CODE_ROOT / "reports" / "autonomous_music_label_v2"
MEMORY_DIR = CODE_ROOT / "data" / "music_label_agent" / "memory"
CONFIG_PATH = CODE_ROOT / "config" / "music_label_agent.yaml"
DASHBOARD_JSON = CODE_ROOT / "data" / "music_label_agent" / "dashboard.json"
RUNS_DIR = CODE_ROOT / "data" / "music_label_agent" / "runs"


def ensure_dirs() -> dict[str, Path]:
    for d in (REPORTS_DIR, MEMORY_DIR, RUNS_DIR, DASHBOARD_JSON.parent):
        d.mkdir(parents=True, exist_ok=True)
    return {
        "reports": REPORTS_DIR,
        "memory": MEMORY_DIR,
        "runs": RUNS_DIR,
        "dashboard": DASHBOARD_JSON,
        "config": CONFIG_PATH,
    }


def trend_drive_root() -> Path:
    return Path(
        os.environ.get("STATEVERGE_TREND_DRIVE_ROOT", "/Volumes/SV_BACKUP/trend_drive")
    ).expanduser()
