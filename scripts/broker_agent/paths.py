"""Paths for Robinhood + Moomoo broker agent."""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
AGENT_DIR = Path(__file__).resolve().parent

DATA = REPO_ROOT / "data" / "broker_agent"
SNAPSHOTS = DATA / "snapshots"
REPORTS = DATA / "reports"
LOGS = REPO_ROOT / "logs" / "broker_agent"

AGENT_STATUS_JSON = DATA / "broker_agent_status.json"
LATEST_PORTFOLIO_JSON = DATA / "latest_portfolio.json"
LATEST_REPORT_MD = REPORTS / "latest_portfolio.md"

CONTROL_CENTER_LOG = Path.home() / "StateVerge_Control_Center" / "logs" / "broker_agent_v1.md"


def repo_root() -> Path:
    return Path(os.environ.get("STATEVERGE_ROOT", str(REPO_ROOT))).expanduser().resolve()


def ensure_dirs() -> dict[str, bool]:
    out: dict[str, bool] = {}
    for name, d in (
        ("data", DATA),
        ("snapshots", SNAPSHOTS),
        ("reports", REPORTS),
        ("logs", LOGS),
    ):
        try:
            d.mkdir(parents=True, exist_ok=True)
            out[name] = d.is_dir()
        except OSError:
            out[name] = False
    return out
