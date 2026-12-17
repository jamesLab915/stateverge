#!/usr/bin/env python3
"""
List ALL options with DTE >= 2 years and ask <= $0.05 (calls + puts).

  PYTHONPATH=. python scripts/ai_leaps_tracker/run_scan_all.py
  PYTHONPATH=. python scripts/ai_leaps_tracker/run_scan_all.py --max-ask 0.05 --min-dte 730
  PYTHONPATH=. python scripts/ai_leaps_tracker/run_scan_all.py --symbols ADBE,AMD,QCOM

Requires: pip install yfinance pandas pyyaml
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent.parent
_TRACKER = Path(__file__).resolve().parent
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))
if str(_TRACKER) not in sys.path:
    sys.path.insert(0, str(_TRACKER))

from _paths import DATA, REPORTS, ensure_dirs
from leaps_scan import scan_all_leaps
from watchlist import load_watchlist


def _day() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Scan all LEAPS (≥2y) with ask ≤ cap across watchlist",
    )
    ap.add_argument("--min-dte", type=int, default=730, help="Minimum days to expiration")
    ap.add_argument("--max-ask", type=float, default=0.05, help="Maximum ask price (USD)")
    ap.add_argument(
        "--min-otm-pct",
        type=float,
        default=0.0,
        help="Minimum OTM %% (0 = any strike)",
    )
    ap.add_argument("--symbols", help="Comma-separated tickers (default: full AI watchlist)")
    ap.add_argument("--calls-only", action="store_true")
    ap.add_argument("--puts-only", action="store_true")
    ap.add_argument("--sleep", type=float, default=0.35, help="Seconds between tickers")
    args = ap.parse_args(argv)

    try:
        import yfinance  # noqa: F401
    except ImportError:
        print("Install: pip install yfinance pandas", file=sys.stderr)
        return 2

    ensure_dirs()
    cfg, entries = load_watchlist()
    if args.symbols:
        want = {s.strip().upper() for s in args.symbols.split(",") if s.strip()}
        symbols = sorted(want)
    else:
        symbols = sorted({e.symbol for e in entries})

    calls = not args.puts_only
    puts = not args.calls_only

    all_hits = []
    for i, sym in enumerate(symbols):
        print(f"[scan] ({i + 1}/{len(symbols)}) {sym}…", flush=True)
        hits = scan_all_leaps(
            sym,
            min_dte=args.min_dte,
            max_ask=args.max_ask,
            min_otm_pct=args.min_otm_pct,
            calls=calls,
            puts=puts,
        )
        all_hits.extend(hits)
        if args.sleep > 0 and i + 1 < len(symbols):
            time.sleep(args.sleep)

    all_hits.sort(key=lambda h: (h.underlying, h.ask, h.expiration, h.strike))

    day = _day()
    csv_path = REPORTS / f"leaps_all_ask{args.max_ask:.2f}_{day}.csv"
    md_path = REPORTS / f"leaps_all_ask{args.max_ask:.2f}_{day}.md"
    snap_path = DATA / "snapshots" / f"leaps_all_{day}.json"
    snap_path.parent.mkdir(parents=True, exist_ok=True)

    fields = [
        "underlying",
        "type",
        "expiration",
        "dte",
        "strike",
        "spot",
        "otm_pct",
        "bid",
        "ask",
        "open_interest",
        "volume",
        "contract_symbol",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for h in all_hits:
            w.writerow(
                {
                    "underlying": h.underlying,
                    "type": h.option_type,
                    "expiration": h.expiration,
                    "dte": h.dte,
                    "strike": h.strike,
                    "spot": round(h.spot, 4),
                    "otm_pct": round(h.otm_pct * 100, 2),
                    "bid": h.bid,
                    "ask": h.ask,
                    "open_interest": h.open_interest,
                    "volume": h.volume,
                    "contract_symbol": h.contract_symbol,
                }
            )

    lines = [
        f"# LEAPS scan — ask ≤ ${args.max_ask:.2f}, DTE ≥ {args.min_dte}",
        "",
        f"Date: {day} · Symbols: {len(symbols)} · **Contracts: {len(all_hits)}**",
        "",
        "| Symbol | C/P | Exp | DTE | Strike | Spot | OTM% | Ask | OI | Vol |",
        "|--------|-----|-----|-----|--------|------|------|-----|----|-----|",
    ]
    for h in all_hits:
        cp = "C" if h.option_type == "call" else "P"
        lines.append(
            f"| {h.underlying} | {cp} | {h.expiration} | {h.dte} | {h.strike:g} | "
            f"{h.spot:g} | {h.otm_pct * 100:.0f}% | {h.ask:.2f} | {h.open_interest} | {h.volume} |"
        )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    snap = {
        "date": day,
        "filters": {
            "min_dte": args.min_dte,
            "max_ask": args.max_ask,
            "min_otm_pct": args.min_otm_pct,
        },
        "symbol_count": len(symbols),
        "contract_count": len(all_hits),
        "contracts": [
            {
                "underlying": h.underlying,
                "type": h.option_type,
                "expiration": h.expiration,
                "dte": h.dte,
                "strike": h.strike,
                "ask": h.ask,
                "bid": h.bid,
                "otm_pct": h.otm_pct,
                "contract_symbol": h.contract_symbol,
            }
            for h in all_hits
        ],
    }
    snap_path.write_text(json.dumps(snap, indent=2), encoding="utf-8")
    (DATA / "latest_leaps_all.json").write_text(json.dumps(snap, indent=2), encoding="utf-8")

    print(f"[scan] {len(all_hits)} contracts → {csv_path}")
    print(f"[scan] markdown → {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
