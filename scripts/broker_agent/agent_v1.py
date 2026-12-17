#!/usr/bin/env python3
"""Robinhood + Moomoo broker agent v1 — portfolio sync, quotes, diagnostics."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_AGENT_DIR = Path(__file__).resolve().parent
_SCRIPTS = _AGENT_DIR.parent
_REPO = _SCRIPTS.parent
for p in (_REPO, _SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from broker_agent.config import load_config, load_permissions, trading_allowed  # noqa: E402
from broker_agent.paths import AGENT_STATUS_JSON, ensure_dirs  # noqa: E402
from broker_agent.portfolio import load_latest_snapshot, sync_portfolio  # noqa: E402


def _utc_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _write_status(body: dict[str, Any]) -> None:
    ensure_dirs()
    AGENT_STATUS_JSON.write_text(json.dumps(body, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def probe_brokers(*, live: bool = False) -> dict[str, Any]:
    cfg = load_config()
    out: dict[str, Any] = {"updated_at": _utc_iso(), "live": live, "brokers": {}}
    if cfg.get("robinhood_enabled"):
        try:
            from src.integrations.robinhood_client import probe as rh_probe  # noqa: E402

            out["brokers"]["robinhood"] = rh_probe(live=live)
        except Exception as e:  # noqa: BLE001
            out["brokers"]["robinhood"] = {"ready": False, "error": str(e)}
    if cfg.get("moomoo_enabled"):
        try:
            from src.integrations.moomoo_client import probe as mm_probe  # noqa: E402

            out["brokers"]["moomoo"] = mm_probe(live=live)
        except Exception as e:  # noqa: BLE001
            out["brokers"]["moomoo"] = {"ready": False, "error": str(e)}
    ready = [b.get("ready") for b in out["brokers"].values() if isinstance(b, dict)]
    out["any_ready"] = any(ready)
    out["all_ready"] = bool(ready) and all(ready)
    return out


def fetch_quotes(symbols: list[str]) -> dict[str, Any]:
    cfg = load_config()
    clean = [s.strip().upper() for s in symbols if s.strip()]
    if not clean:
        clean = list(cfg.get("default_quote_symbols") or [])

    result: dict[str, Any] = {
        "updated_at": _utc_iso(),
        "symbols": clean,
        "robinhood": [],
        "moomoo": [],
        "errors": {},
    }

    if cfg.get("robinhood_enabled"):
        try:
            from src.integrations.robinhood_client import get_quotes as rh_quotes  # noqa: E402

            result["robinhood"] = rh_quotes(clean)
        except Exception as e:  # noqa: BLE001
            result["errors"]["robinhood"] = str(e)

    if cfg.get("moomoo_enabled"):
        try:
            from src.integrations.moomoo_client import get_market_snapshot  # noqa: E402

            result["moomoo"] = get_market_snapshot(clean)
        except Exception as e:  # noqa: BLE001
            result["errors"]["moomoo"] = str(e)

    result["ok"] = bool(result["robinhood"] or result["moomoo"])
    return result


def status_snapshot(*, live: bool = False) -> dict[str, Any]:
    cfg = load_config()
    perms = load_permissions()
    latest = load_latest_snapshot()
    probes = probe_brokers(live=live)
    return {
        "version": "broker_agent_v1",
        "updated_at": _utc_iso(),
        "config": cfg,
        "permissions": perms,
        "trading_allowed": {
            "robinhood": trading_allowed(broker="robinhood"),
            "moomoo": trading_allowed(broker="moomoo"),
        },
        "probes": probes,
        "latest_portfolio_at": (latest or {}).get("updated_at"),
        "latest_symbol_count": ((latest or {}).get("unified") or {}).get("symbol_count"),
        "dirs": ensure_dirs(),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Robinhood + Moomoo broker agent v1")
    ap.add_argument(
        "command",
        choices=("status", "probe", "sync-portfolio", "portfolio", "quotes", "diagnose"),
    )
    ap.add_argument("--live", action="store_true", help="Attempt live broker connections")
    ap.add_argument("--symbols", default="", help="Comma-separated tickers for quotes")
    args = ap.parse_args()

    if args.command == "diagnose":
        from broker_agent.diagnose import main as diag_main  # noqa: E402

        return diag_main(live=args.live)

    if args.command == "status":
        snap = status_snapshot(live=args.live)
        _write_status(snap)
        print(json.dumps(snap, indent=2, ensure_ascii=False))
        return 0

    if args.command == "probe":
        result = probe_brokers(live=args.live)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0 if result.get("any_ready") else 2

    if args.command == "sync-portfolio":
        result = sync_portfolio()
        _write_status(status_snapshot(live=False))
        print(json.dumps(
            {
                "ok": result.get("ok"),
                "paths": result.get("paths"),
                "errors": result.get("errors"),
                "symbol_count": ((result.get("snapshot") or {}).get("unified") or {}).get("symbol_count"),
            },
            indent=2,
            ensure_ascii=False,
        ))
        return 0 if result.get("ok") else 2

    if args.command == "portfolio":
        latest = load_latest_snapshot()
        if not latest:
            print(json.dumps({"ok": False, "error": "no snapshot — run sync-portfolio first"}, indent=2))
            return 1
        print(json.dumps(latest, indent=2, ensure_ascii=False))
        return 0

    syms = [s.strip() for s in args.symbols.split(",") if s.strip()]
    quotes = fetch_quotes(syms)
    print(json.dumps(quotes, indent=2, ensure_ascii=False))
    return 0 if quotes.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
