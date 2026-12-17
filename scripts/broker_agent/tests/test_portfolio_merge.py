#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parent.parent.parent
_REPO = _SCRIPTS.parent
for p in (_REPO, _SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from broker_agent.portfolio import merge_portfolios  # noqa: E402


def test_merge_same_symbol_two_brokers():
    rh = {
        "positions": [{"symbol": "AAPL", "quantity": 10, "average_cost": 150}],
        "position_count": 1,
    }
    mm = {
        "positions": [{"symbol": "AAPL", "quantity": 5, "average_cost": 160}],
        "position_count": 1,
        "trade_env": "SIMULATE",
    }
    merged = merge_portfolios(robinhood=rh, moomoo=mm)
    assert merged["symbol_count"] == 1
    row = merged["by_symbol"]["AAPL"]
    assert row["total_quantity"] == 15
    assert len(row["brokers"]) == 2


def test_merge_distinct_symbols():
    rh = {"positions": [{"symbol": "MSFT", "quantity": 2}], "position_count": 1}
    mm = {"positions": [{"symbol": "NVDA", "quantity": 3}], "position_count": 1}
    merged = merge_portfolios(robinhood=rh, moomoo=mm)
    assert merged["symbol_count"] == 2
    assert set(merged["symbols"]) == {"MSFT", "NVDA"}
