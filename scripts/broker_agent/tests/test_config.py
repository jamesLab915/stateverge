#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent.parent
_REPO = _SCRIPTS.parent
for p in (_REPO, _SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from broker_agent.config import load_config, load_permissions, trading_allowed  # noqa: E402


def test_load_config_defaults():
    cfg = load_config()
    assert cfg["version"] == "broker_agent_v1"
    assert cfg["real_trading_disabled"] is True
    assert cfg["moomoo_trade_env"] in ("SIMULATE", "REAL")


def test_trading_blocked_by_default():
    assert trading_allowed(broker="robinhood") is False
    assert trading_allowed(broker="moomoo") is False


def test_permissions_no_credential_logging():
    perms = load_permissions()
    assert perms.get("log_credentials") is False
