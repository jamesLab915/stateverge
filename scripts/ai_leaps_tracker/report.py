"""Write daily Markdown + CSV reports."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from .scores import SymbolScores


def _ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def write_reports(
    rows: list[SymbolScores],
    *,
    reports_dir: Path,
    data_dir: Path,
    weights: dict[str, float],
) -> tuple[Path, Path, Path]:
    reports_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)
    day = _ts()
    sorted_rows = sorted(rows, key=lambda r: r.composite, reverse=True)

    csv_path = reports_dir / f"ai_leaps_tracker_{day}.csv"
    md_path = reports_dir / f"ai_leaps_tracker_{day}.md"
    snap_path = data_dir / "snapshots" / f"{day}.json"
    snap_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "symbol",
        "ai_trend",
        "tier",
        "quality",
        "valuation",
        "catalyst",
        "leaps_note",
        "ai_strategic",
        "quality_score",
        "valuation_score",
        "leaps_pricing",
        "composite",
        "drawdown_52w_pct",
        "spot",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in sorted_rows:
            w.writerow(
                {
                    "symbol": r.symbol,
                    "ai_trend": r.ai_trend,
                    "tier": r.tier,
                    "quality": r.quality_label,
                    "valuation": r.valuation_label,
                    "catalyst": r.catalyst,
                    "leaps_note": r.leaps_note,
                    "ai_strategic": r.ai_strategic,
                    "quality_score": r.quality,
                    "valuation_score": r.valuation,
                    "leaps_pricing": r.leaps_pricing,
                    "composite": r.composite,
                    "drawdown_52w_pct": r.drawdown_52w_pct,
                    "spot": r.spot,
                }
            )

    w_ai = int(weights.get("ai_strategic", 0.4) * 100)
    w_q = int(weights.get("quality", 0.25) * 100)
    w_v = int(weights.get("valuation", 0.20) * 100)
    w_l = int(weights.get("leaps_pricing", 0.15) * 100)

    lines = [
        f"# AI Future Leaders + LEAPS Tracker — {day}",
        "",
        f"Composite weights: AI {w_ai}% · Quality {w_q}% · Valuation {w_v}% · LEAPS {w_l}%",
        "",
        "> Not investment advice. Catalyst notes are manual; verify before trading.",
        "",
        "## Ranked universe",
        "",
        "| Symbol | AI trend | Quality | Valuation | Catalyst | LEAPS | AI | Q | V | L | **Total** |",
        "|--------|----------|---------|-----------|----------|-------|----|----|----|----|----------|",
    ]
    for r in sorted_rows:
        leaps_col = str(int(r.leaps_pricing)) if r.leaps_pricing else "—"
        if r.leaps_note and r.leaps_pricing > 0:
            leaps_col = f"{int(r.leaps_pricing)}"
        lines.append(
            f"| {r.symbol} | {r.ai_trend} | {r.quality_label} | {r.valuation_label} | "
            f"{r.catalyst[:36]} | {leaps_col} | {int(r.ai_strategic)} | {int(r.quality)} | "
            f"{int(r.valuation)} | {int(r.leaps_pricing)} | **{int(r.composite)}** |"
        )
    lines.extend(
        [
            "",
            "## LEAPS detail (ask ≤ cap, DTE ≥ 2y, deep OTM calls)",
            "",
        ]
    )
    leaps_rows = [r for r in sorted_rows if r.leaps]
    if not leaps_rows:
        lines.append("_No contracts matched filters today (install `yfinance` or check spot/chain)._")
    else:
        lines.append("| Symbol | Contract | Ask | OTM% | DTE | OI |")
        lines.append("|--------|----------|-----|------|-----|-----|")
        for r in leaps_rows:
            h = r.leaps
            assert h is not None
            lines.append(
                f"| {r.symbol} | {h.contract_symbol or h.strike} | {h.ask:.2f} | "
                f"{h.otm_pct*100:.0f}% | {h.dte} | {h.open_interest} |"
            )
    lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")

    payload = {
        "date": day,
        "weights": weights,
        "rows": [
            {
                "symbol": r.symbol,
                "composite": r.composite,
                "scores": {
                    "ai_strategic": r.ai_strategic,
                    "quality": r.quality,
                    "valuation": r.valuation,
                    "leaps_pricing": r.leaps_pricing,
                },
                "labels": {
                    "quality": r.quality_label,
                    "valuation": r.valuation_label,
                },
                "catalyst": r.catalyst,
                "leaps": (
                    {
                        "expiration": r.leaps.expiration,
                        "strike": r.leaps.strike,
                        "ask": r.leaps.ask,
                        "dte": r.leaps.dte,
                        "otm_pct": r.leaps.otm_pct,
                    }
                    if r.leaps
                    else None
                ),
            }
            for r in sorted_rows
        ],
    }
    snap_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    latest = data_dir / "latest.json"
    latest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return csv_path, md_path, snap_path
