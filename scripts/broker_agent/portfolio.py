#!/usr/bin/env python3
"""Unified portfolio merge + report writers."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parent.parent.parent
_SCRIPTS = Path(__file__).resolve().parent.parent
for p in (_REPO, _SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from broker_agent.config import load_config  # noqa: E402
from broker_agent.paths import (  # noqa: E402
    LATEST_PORTFOLIO_JSON,
    LATEST_REPORT_MD,
    SNAPSHOTS,
    ensure_dirs,
)


def _utc_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _snapshot_name() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def normalize_position(row: dict[str, Any], *, broker: str) -> dict[str, Any]:
    sym = str(row.get("symbol") or "").strip().upper()
    return {
        "broker": broker,
        "symbol": sym,
        "quantity": float(row.get("quantity") or 0),
        "average_cost": row.get("average_cost"),
        "equity": row.get("equity") or row.get("market_value"),
        "raw": {k: v for k, v in row.items() if k not in ("symbol", "quantity")},
    }


def merge_portfolios(
    *,
    robinhood: dict[str, Any] | None,
    moomoo: dict[str, Any] | None,
) -> dict[str, Any]:
    """Combine per-broker positions into a unified view keyed by symbol."""
    by_symbol: dict[str, dict[str, Any]] = {}
    brokers: dict[str, Any] = {}

    for label, payload in (("robinhood", robinhood), ("moomoo", moomoo)):
        if not payload:
            continue
        brokers[label] = {
            "position_count": payload.get("position_count", 0),
            "account": payload.get("account"),
            "trade_env": payload.get("trade_env"),
            "market": payload.get("market"),
        }
        for row in payload.get("positions") or []:
            if not isinstance(row, dict):
                continue
            norm = normalize_position(row, broker=label)
            sym = norm["symbol"]
            if not sym:
                continue
            bucket = by_symbol.setdefault(
                sym,
                {
                    "symbol": sym,
                    "total_quantity": 0.0,
                    "brokers": [],
                },
            )
            bucket["total_quantity"] += norm["quantity"]
            bucket["brokers"].append(norm)

    symbols = sorted(by_symbol.keys())
    return {
        "updated_at": _utc_iso(),
        "symbol_count": len(symbols),
        "symbols": symbols,
        "by_symbol": by_symbol,
        "brokers": brokers,
        "sources": {
            "robinhood": robinhood is not None,
            "moomoo": moomoo is not None,
        },
    }


def _format_money(v: Any) -> str:
    if v is None:
        return "—"
    try:
        return f"${float(v):,.2f}"
    except (TypeError, ValueError):
        return str(v)


def write_markdown_report(snapshot: dict[str, Any], path: Path) -> Path:
    lines = [
        "# Broker portfolio snapshot",
        "",
        f"- Updated: `{snapshot.get('updated_at', '')}`",
        f"- Symbols: **{snapshot.get('symbol_count', 0)}**",
        "",
        "## Per broker",
        "",
    ]
    for broker, meta in (snapshot.get("unified") or {}).get("brokers", {}).items():
        lines.append(f"### {broker}")
        lines.append(f"- Positions: {meta.get('position_count', 0)}")
        if meta.get("trade_env"):
            lines.append(f"- Trade env: `{meta['trade_env']}`")
        if meta.get("market"):
            lines.append(f"- Market: `{meta['market']}`")
        acct = meta.get("account") or {}
        if acct:
            lines.append(f"- Equity: {_format_money(acct.get('equity'))}")
            lines.append(f"- Cash: {_format_money(acct.get('cash'))}")
        lines.append("")

    lines.extend(["## Holdings (merged)", ""])
    unified = snapshot.get("unified") or {}
    by_symbol = unified.get("by_symbol") or {}
    if not by_symbol:
        lines.append("_No positions._")
    else:
        lines.append("| Symbol | Total qty | Brokers |")
        lines.append("|--------|-----------|---------|")
        for sym in sorted(by_symbol.keys()):
            row = by_symbol[sym]
            broker_bits = ", ".join(
                f"{b['broker']}:{b['quantity']:g}" for b in row.get("brokers") or []
            )
            lines.append(f"| {sym} | {row.get('total_quantity', 0):g} | {broker_bits} |")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def save_snapshot(body: dict[str, Any], *, write_reports: bool = True) -> dict[str, str]:
    ensure_dirs()
    stamp = _snapshot_name()
    snap_path = SNAPSHOTS / f"portfolio_{stamp}.json"
    snap_path.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    LATEST_PORTFOLIO_JSON.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    out = {"snapshot_json": str(snap_path), "latest_json": str(LATEST_PORTFOLIO_JSON)}
    if write_reports:
        md_path = write_markdown_report(body, LATEST_REPORT_MD)
        out["report_md"] = str(md_path)
    return out


def load_latest_snapshot() -> dict[str, Any] | None:
    if not LATEST_PORTFOLIO_JSON.is_file():
        return None
    try:
        data = json.loads(LATEST_PORTFOLIO_JSON.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def sync_portfolio(*, live_errors: bool = True) -> dict[str, Any]:
    """Fetch Robinhood + Moomoo portfolios and persist unified snapshot."""
    cfg = load_config()
    errors: dict[str, str] = {}
    robinhood_data: dict[str, Any] | None = None
    moomoo_data: dict[str, Any] | None = None

    if cfg.get("robinhood_enabled"):
        try:
            from src.integrations.robinhood_client import get_portfolio as rh_portfolio  # noqa: E402

            robinhood_data = rh_portfolio()
        except Exception as e:  # noqa: BLE001
            errors["robinhood"] = str(e)
            if live_errors:
                robinhood_data = None

    if cfg.get("moomoo_enabled"):
        try:
            from src.integrations.moomoo_client import get_portfolio as mm_portfolio  # noqa: E402

            moomoo_data = mm_portfolio()
        except Exception as e:  # noqa: BLE001
            errors["moomoo"] = str(e)
            if live_errors:
                moomoo_data = None

    unified = merge_portfolios(robinhood=robinhood_data, moomoo=moomoo_data)
    body: dict[str, Any] = {
        "version": "broker_agent_portfolio_v1",
        "updated_at": _utc_iso(),
        "config": {
            "robinhood_enabled": cfg.get("robinhood_enabled"),
            "moomoo_enabled": cfg.get("moomoo_enabled"),
            "moomoo_trade_env": cfg.get("moomoo_trade_env"),
        },
        "robinhood": robinhood_data,
        "moomoo": moomoo_data,
        "unified": unified,
        "errors": errors,
    }
    paths = save_snapshot(body, write_reports=bool(cfg.get("sync_write_reports")))
    ok = bool(robinhood_data or moomoo_data)
    return {"ok": ok, "paths": paths, "snapshot": body, "errors": errors}
