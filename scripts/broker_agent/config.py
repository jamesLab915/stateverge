#!/usr/bin/env python3
"""Load/save broker agent v1 settings and permissions."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

CONFIG_REL = Path("config") / "broker_agent_v1.json"
PERMISSIONS_REL = Path("config") / "broker_permissions.json"

DEFAULTS: dict[str, Any] = {
    "version": "broker_agent_v1",
    "robinhood_enabled": True,
    "moomoo_enabled": True,
    "real_trading_disabled": True,
    "moomoo_trade_env": "SIMULATE",
    "moomoo_opend_host": "127.0.0.1",
    "moomoo_opend_port": 11111,
    "moomoo_market": "US",
    "default_quote_symbols": ["AAPL", "MSFT", "NVDA", "GOOGL", "META"],
    "sync_write_reports": True,
    "portfolio_snapshot_retention_days": 30,
}

PERMISSION_DEFAULTS: dict[str, Any] = {
    "version": "broker_agent_permissions_v1",
    "real_trading": False,
    "robinhood_place_orders": False,
    "moomoo_place_orders": False,
    "moomoo_simulate_only": True,
    "log_credentials": False,
    "allowed_order_types": ["market", "limit"],
    "max_order_notional_usd": 0,
    "require_manual_confirm_before_order": True,
}


def _root() -> Path:
    return Path(os.environ.get("STATEVERGE_ROOT", str(Path.home() / "StateVerge"))).expanduser()


def _load_json(path: Path, defaults: dict[str, Any]) -> dict[str, Any]:
    out = dict(defaults)
    if not path.is_file():
        return out
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return out
    if not isinstance(data, dict):
        return out
    for k in defaults:
        if k in data:
            out[k] = data[k]
    return out


def load_config() -> dict[str, Any]:
    cfg = _load_json(_root() / CONFIG_REL, DEFAULTS)
    cfg["robinhood_enabled"] = bool(cfg.get("robinhood_enabled", True))
    cfg["moomoo_enabled"] = bool(cfg.get("moomoo_enabled", True))
    cfg["real_trading_disabled"] = bool(cfg.get("real_trading_disabled", True))
    cfg["sync_write_reports"] = bool(cfg.get("sync_write_reports", True))
    try:
        cfg["moomoo_opend_port"] = int(cfg.get("moomoo_opend_port") or 11111)
    except (TypeError, ValueError):
        cfg["moomoo_opend_port"] = 11111
    env = str(cfg.get("moomoo_trade_env") or "SIMULATE").strip().upper()
    cfg["moomoo_trade_env"] = env if env in ("SIMULATE", "REAL") else "SIMULATE"
    syms = cfg.get("default_quote_symbols") or []
    cfg["default_quote_symbols"] = [str(s).strip().upper() for s in syms if str(s).strip()]
    return cfg


def load_permissions() -> dict[str, Any]:
    perms = _load_json(_root() / PERMISSIONS_REL, PERMISSION_DEFAULTS)
    for k in (
        "real_trading",
        "robinhood_place_orders",
        "moomoo_place_orders",
        "moomoo_simulate_only",
        "log_credentials",
        "require_manual_confirm_before_order",
    ):
        perms[k] = bool(perms.get(k, PERMISSION_DEFAULTS[k]))
    return perms


def trading_allowed(*, broker: str) -> bool:
    cfg = load_config()
    perms = load_permissions()
    if cfg.get("real_trading_disabled") or not perms.get("real_trading"):
        return False
    if broker == "robinhood":
        return bool(perms.get("robinhood_place_orders"))
    if broker == "moomoo":
        if perms.get("moomoo_simulate_only") and str(cfg.get("moomoo_trade_env")).upper() == "REAL":
            return False
        return bool(perms.get("moomoo_place_orders"))
    return False
