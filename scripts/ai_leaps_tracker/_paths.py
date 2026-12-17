"""Paths for AI LEAPS tracker (repo-relative)."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TRACKER_DIR = Path(__file__).resolve().parent
WATCHLIST = TRACKER_DIR / "watchlist_ai_future_leaders.yaml"
DATA = REPO_ROOT / "data" / "ai_leaps_tracker"
DOCS = REPO_ROOT / "docs" / "ai_leaps_tracker"
REPORTS = DOCS / "reports"
LOGS = REPO_ROOT / "logs" / "ai_leaps_tracker"


def ensure_dirs() -> None:
    for d in (DATA, DOCS, REPORTS, LOGS, DATA / "snapshots"):
        d.mkdir(parents=True, exist_ok=True)
