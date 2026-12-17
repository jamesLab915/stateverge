"""Fetch quote + metrics from FMP for scoring."""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parent.parent.parent
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from src.integrations.fmp_client import FMPClient, FMPError
from src.integrations.media_sources import load_env_from_dotenv_file


@dataclass
class FundamentalsSnapshot:
    symbol: str
    price: float | None = None
    year_high: float | None = None
    year_low: float | None = None
    market_cap: float | None = None
    roe: float | None = None
    roic: float | None = None
    revenue_growth_yoy: float | None = None
    net_income: float | None = None
    error: str = ""


def _f(row: dict[str, Any], *keys: str) -> float | None:
    for k in keys:
        v = row.get(k)
        if v is None:
            continue
        try:
            return float(v)
        except (TypeError, ValueError):
            continue
    return None


def fetch_fundamentals(
    symbols: list[str],
    *,
    sleep_s: float = 0.25,
) -> dict[str, FundamentalsSnapshot]:
    load_env_from_dotenv_file()
    client = FMPClient()
    out: dict[str, FundamentalsSnapshot] = {}
    for sym in symbols:
        snap = FundamentalsSnapshot(symbol=sym)
        try:
            qrows = client.quote(sym)
            if qrows:
                q = qrows[0]
                snap.price = _f(q, "price")
                snap.year_high = _f(q, "yearHigh", "year_high")
                snap.year_low = _f(q, "yearLow", "year_low")
                snap.market_cap = _f(q, "marketCap", "market_cap")
            km = client.key_metrics_ttm(sym)
            if km:
                m = km[0]
                snap.roe = _f(m, "returnOnEquityTTM", "roe")
                snap.roic = _f(m, "returnOnInvestedCapitalTTM", "roic")
            inc = client.income_statement(sym, period="annual", limit=2)
            if len(inc) >= 2:
                r0 = _f(inc[0], "revenue") or 0
                r1 = _f(inc[1], "revenue") or 0
                if r1 > 0:
                    snap.revenue_growth_yoy = (r0 - r1) / r1
                snap.net_income = _f(inc[0], "netIncome", "net_income")
            elif len(inc) == 1:
                snap.net_income = _f(inc[0], "netIncome", "net_income")
        except FMPError as e:
            snap.error = str(e)
        out[sym] = snap
        if sleep_s > 0:
            time.sleep(sleep_s)
    return out
