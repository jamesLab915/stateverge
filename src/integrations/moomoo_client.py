"""
Moomoo OpenAPI client wrapper for StateVerge broker agent.

Requires:
  1. ``moomoo-api`` Python package
  2. OpenD gateway running and logged in (default 127.0.0.1:11111)

Environment::

    MOOMOO_OPEND_HOST=127.0.0.1
    MOOMOO_OPEND_PORT=11111
    MOOMOO_TRADE_ENV=SIMULATE   # or REAL
    MOOMOO_MARKET=US

Smoke test::

    PYTHONPATH=. python -m src.integrations.moomoo_client --probe
    PYTHONPATH=. python -m src.integrations.moomoo_client --snapshot US.AAPL
"""

from __future__ import annotations

import argparse
import json
import os
import socket
from typing import Any

from .media_sources import load_env_from_dotenv_file

_LOG = "[moomoo]"


class MoomooError(RuntimeError):
    """Import, connection, or API failure."""


def _env_int(name: str, default: int) -> int:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _trade_env_name() -> str:
    env = (os.environ.get("MOOMOO_TRADE_ENV") or "SIMULATE").strip().upper()
    return env if env in ("SIMULATE", "REAL") else "SIMULATE"


def _market_prefix() -> str:
    m = (os.environ.get("MOOMOO_MARKET") or "US").strip().upper()
    return m if m in ("US", "HK", "SH", "SZ") else "US"


def _import_moomoo():
    try:
        from moomoo import (  # type: ignore[import-untyped]
            OpenQuoteContext,
            OpenSecTradeContext,
            RET_OK,
            TrdEnv,
            TrdMarket,
        )
    except ImportError as e:
        raise MoomooError(
            "moomoo-api not installed — pip install -r requirements-broker-agent.txt"
        ) from e
    return OpenQuoteContext, OpenSecTradeContext, RET_OK, TrdEnv, TrdMarket


def _opend_endpoint() -> tuple[str, int]:
    host = (os.environ.get("MOOMOO_OPEND_HOST") or "127.0.0.1").strip() or "127.0.0.1"
    port = _env_int("MOOMOO_OPEND_PORT", 11111)
    return host, port


def _tcp_reachable(host: str, port: int, *, timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _to_plain_symbol(code: str) -> str:
    """``US.AAPL`` -> ``AAPL``."""
    c = (code or "").strip().upper()
    if "." in c:
        return c.split(".", 1)[1]
    return c


def _to_moomoo_code(symbol: str, market: str | None = None) -> str:
    s = (symbol or "").strip().upper()
    if "." in s:
        return s
    prefix = (market or _market_prefix()).upper()
    return f"{prefix}.{s}"


def probe(*, live: bool = False) -> dict[str, Any]:
    load_env_from_dotenv_file()
    host, port = _opend_endpoint()
    out: dict[str, Any] = {
        "broker": "moomoo",
        "package": "moomoo-api",
        "opend_host": host,
        "opend_port": port,
        "trade_env": _trade_env_name(),
        "market": _market_prefix(),
        "ready": False,
        "live": live,
    }
    try:
        _import_moomoo()
        out["package_installed"] = True
    except MoomooError as e:
        out["package_installed"] = False
        out["error"] = str(e)
        return out

    out["opend_reachable"] = _tcp_reachable(host, port)
    if not out["opend_reachable"]:
        out["error"] = (
            f"OpenD not reachable at {host}:{port} — install/start OpenD "
            "(https://www.moomoo.com/download/OpenAPI)"
        )
        return out

    if not live:
        out["ready"] = True
        out["note"] = "OpenD port open; use --live to test quote context"
        return out

    try:
        snap = get_market_snapshot([_to_moomoo_code("AAPL")])
        out["ready"] = bool(snap)
        out["sample_snapshot_count"] = len(snap)
    except MoomooError as e:
        out["error"] = str(e)
    return out


def get_market_snapshot(codes: list[str]) -> list[dict[str, Any]]:
    load_env_from_dotenv_file()
    OpenQuoteContext, _, RET_OK, _, _ = _import_moomoo()
    host, port = _opend_endpoint()
    clean = [_to_moomoo_code(c) for c in codes if str(c).strip()]
    if not clean:
        return []

    ctx = OpenQuoteContext(host=host, port=port)
    try:
        ret, data = ctx.get_market_snapshot(clean)
        if ret != RET_OK:
            raise MoomooError(f"get_market_snapshot ret={ret}")
        if data is None:
            return []
        rows = data.to_dict("records") if hasattr(data, "to_dict") else list(data)
    except MoomooError:
        raise
    except Exception as e:  # noqa: BLE001
        raise MoomooError(f"get_market_snapshot failed: {e}") from e
    finally:
        ctx.close()

    out: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        code = str(row.get("code") or "")
        out.append(
            {
                "code": code,
                "symbol": _to_plain_symbol(code),
                "last_price": row.get("last_price"),
                "open_price": row.get("open_price"),
                "high_price": row.get("high_price"),
                "low_price": row.get("low_price"),
                "prev_close_price": row.get("prev_close_price"),
                "volume": row.get("volume"),
                "turnover": row.get("turnover"),
                "update_time": row.get("update_time"),
            }
        )
    return out


def get_portfolio() -> dict[str, Any]:
    load_env_from_dotenv_file()
    _, OpenSecTradeContext, RET_OK, TrdEnv, TrdMarket = _import_moomoo()
    host, port = _opend_endpoint()
    trade_env = TrdEnv.SIMULATE if _trade_env_name() == "SIMULATE" else TrdEnv.REAL
    market = getattr(TrdMarket, _market_prefix(), TrdMarket.US)

    ctx = OpenSecTradeContext(host=host, port=port)
    try:
        ret, data = ctx.position_list_query(trd_env=trade_env, trd_market=market)
        if ret != RET_OK:
            raise MoomooError(f"position_list_query ret={ret}")
        rows = data.to_dict("records") if data is not None and hasattr(data, "to_dict") else []
    except MoomooError:
        raise
    except Exception as e:  # noqa: BLE001
        raise MoomooError(f"position_list_query failed: {e}") from e
    finally:
        ctx.close()

    positions: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        code = str(row.get("code") or "")
        qty = float(row.get("qty") or 0)
        if qty <= 0:
            continue
        positions.append(
            {
                "symbol": _to_plain_symbol(code),
                "code": code,
                "quantity": qty,
                "average_cost": row.get("cost_price"),
                "market_value": row.get("market_val"),
                "pl_ratio": row.get("pl_ratio"),
                "currency": row.get("currency"),
            }
        )

    return {
        "broker": "moomoo",
        "trade_env": _trade_env_name(),
        "market": _market_prefix(),
        "positions": positions,
        "position_count": len(positions),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Moomoo OpenAPI client")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--portfolio", action="store_true")
    ap.add_argument("--snapshot", help="Comma-separated codes or symbols (e.g. AAPL,US.MSFT)")
    args = ap.parse_args(argv)

    if args.probe:
        print(json.dumps(probe(live=args.live), indent=2))
        return 0
    if args.portfolio:
        print(json.dumps(get_portfolio(), indent=2))
        return 0
    if args.snapshot:
        codes = [s.strip() for s in args.snapshot.split(",") if s.strip()]
        print(json.dumps(get_market_snapshot(codes), indent=2))
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
