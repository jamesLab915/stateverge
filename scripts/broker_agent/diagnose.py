#!/usr/bin/env python3
"""Diagnose Robinhood + Moomoo broker agent v1."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

_AGENT = Path(__file__).resolve().parent
_SCRIPTS = _AGENT.parent
_REPO = _SCRIPTS.parent
for p in (_REPO, _SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from broker_agent.config import load_config, load_permissions  # noqa: E402
from broker_agent.paths import (  # noqa: E402
    AGENT_STATUS_JSON,
    CONTROL_CENTER_LOG,
    DATA,
    LATEST_PORTFOLIO_JSON,
    ensure_dirs,
)

_REQUIRED_MODULES = (
    "agent_v1.py",
    "config.py",
    "paths.py",
    "portfolio.py",
    "diagnose.py",
)

_INTEGRATIONS = (
    "robinhood_client.py",
    "moomoo_client.py",
)


def _check_files(base: Path, names: tuple[str, ...]) -> dict[str, bool]:
    return {n: (base / n).is_file() for n in names}


def main(live: bool = False) -> int:
    cfg = load_config()
    perms = load_permissions()
    dirs = ensure_dirs()
    probes: dict[str, Any] = {}

    if cfg.get("robinhood_enabled"):
        try:
            from src.integrations.robinhood_client import probe as rh_probe  # noqa: E402

            probes["robinhood"] = rh_probe(live=live)
        except Exception as e:  # noqa: BLE001
            probes["robinhood"] = {"ready": False, "error": str(e)}

    if cfg.get("moomoo_enabled"):
        try:
            from src.integrations.moomoo_client import probe as mm_probe  # noqa: E402

            probes["moomoo"] = mm_probe(live=live)
        except Exception as e:  # noqa: BLE001
            probes["moomoo"] = {"ready": False, "error": str(e)}

    report = {
        "version": "broker_agent_diagnose_v1",
        "live_probe": live,
        "config": cfg,
        "permissions": perms,
        "agent_modules": _check_files(_AGENT, _REQUIRED_MODULES),
        "integration_modules": _check_files(_REPO / "src" / "integrations", _INTEGRATIONS),
        "dirs": dirs,
        "artifacts": {
            "status_json": AGENT_STATUS_JSON.is_file(),
            "latest_portfolio_json": LATEST_PORTFOLIO_JSON.is_file(),
            "control_center_log": CONTROL_CENTER_LOG.is_file(),
        },
        "probes": probes,
        "trading_locked": bool(cfg.get("real_trading_disabled") or not perms.get("real_trading")),
    }

    ok_modules = all(report["agent_modules"].values()) and all(report["integration_modules"].values())
    ok_dirs = all(dirs.values())
    any_probe = any(
        isinstance(p, dict) and p.get("ready") for p in probes.values()
    )
    report["ok"] = ok_modules and ok_dirs and (any_probe or not live)

    DATA.mkdir(parents=True, exist_ok=True)
    out_path = DATA / "diagnose_latest.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\n[broker_agent] diagnose written: {out_path}")

    if not ok_modules:
        return 2
    if live and not any_probe:
        return 2
    return 0


if __name__ == "__main__":
    live_flag = "--live" in sys.argv
    raise SystemExit(main(live=live_flag))
