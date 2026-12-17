#!/usr/bin/env python3
"""
AI Trend + Quality + Valuation + LEAPS daily tracker.

  PYTHONPATH=. python scripts/ai_leaps_tracker/run_daily.py
  PYTHONPATH=. python scripts/ai_leaps_tracker/run_daily.py --no-leaps   # FMP only, faster

Requires: FMP_API_KEY in .env; optional yfinance for LEAPS scan.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent.parent
_TRACKER = Path(__file__).resolve().parent
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))
if str(_TRACKER) not in sys.path:
    sys.path.insert(0, str(_TRACKER))

from _paths import DATA, REPORTS, ensure_dirs
from fmp_fetch import fetch_fundamentals
from leaps_scan import scan_leaps_calls
from report import write_reports
from scores import build_composite
from watchlist import load_watchlist


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="AI future leaders + LEAPS composite tracker")
    ap.add_argument(
        "--no-leaps",
        action="store_true",
        help="Skip yfinance LEAPS scan (fundamentals + scores only)",
    )
    ap.add_argument(
        "--symbols",
        help="Comma-separated override (default: full watchlist)",
    )
    args = ap.parse_args(argv)

    ensure_dirs()
    cfg, entries = load_watchlist()
    if args.symbols:
        want = {s.strip().upper() for s in args.symbols.split(",") if s.strip()}
        entries = [e for e in entries if e.symbol in want]
    if not entries:
        print("[ai_leaps] empty universe", file=sys.stderr)
        return 1

    filters = cfg.get("filters") or {}
    weights = cfg.get("weights") or {}
    min_dte = int(filters.get("min_dte", 730))
    max_ask = float(filters.get("max_ask", 0.10))
    min_otm = float(filters.get("min_otm_pct", 0.20))
    min_mcap = float(filters.get("min_market_cap", 2_000_000_000))
    min_dd = float(filters.get("min_drawdown_for_value", 0.20))
    max_hot = float(filters.get("max_drawdown_for_hot_exclude", 0.15))

    syms = [e.symbol for e in entries]
    print(f"[ai_leaps] fetching FMP for {len(syms)} symbols…")
    fundamentals = fetch_fundamentals(syms)

    try:
        import yfinance  # noqa: F401
        has_yf = True
    except ImportError:
        has_yf = False
        if not args.no_leaps:
            print(
                "[ai_leaps] yfinance not installed — LEAPS scores will be 0. "
                "pip install yfinance pandas",
                file=sys.stderr,
            )

    rows = []
    for entry in entries:
        f = fundamentals.get(entry.symbol)
        if f is None:
            continue
        spot = f.price
        leaps_hit = None
        if not args.no_leaps and has_yf and spot:
            leaps_hit = scan_leaps_calls(
                entry.symbol,
                spot,
                min_dte=min_dte,
                max_ask=max_ask,
                min_otm_pct=min_otm,
            )
        row = build_composite(
            entry,
            weights=weights,
            market_cap=f.market_cap,
            roe=f.roe,
            roic=f.roic,
            revenue_growth_yoy=f.revenue_growth_yoy,
            net_income=f.net_income,
            price=spot,
            year_high=f.year_high,
            year_low=f.year_low,
            leaps_hit=leaps_hit,
            min_market_cap=min_mcap,
            min_drawdown_for_value=min_dd,
            max_drawdown_for_hot_exclude=max_hot,
            max_ask=max_ask,
        )
        if f.error:
            row.leaps_note = (row.leaps_note + f" | fmp: {f.error}").strip(" |")
        rows.append(row)

    csv_p, md_p, snap_p = write_reports(
        rows, reports_dir=REPORTS, data_dir=DATA, weights=weights
    )
    print(f"[ai_leaps] wrote {md_p}")
    print(f"[ai_leaps] wrote {csv_p}")
    print(f"[ai_leaps] snapshot {snap_p}")
    top = sorted(rows, key=lambda r: r.composite, reverse=True)[:5]
    for r in top:
        print(
            f"  {r.symbol:6} composite={r.composite:.0f}  "
            f"AI={r.ai_strategic:.0f} Q={r.quality:.0f} V={r.valuation:.0f} L={r.leaps_pricing:.0f}  "
            f"{r.valuation_label}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
