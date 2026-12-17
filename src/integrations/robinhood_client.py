"""
Robinhood API client wrapper for StateVerge broker agent.

Uses unofficial ``robin-stocks`` (not a Robinhood official API).

Environment (after loading ``.env``):

    ROBINHOOD_USERNAME
    ROBINHOOD_PASSWORD
    ROBINHOOD_MFA_SECRET   — optional TOTP secret for programmatic MFA

Smoke test::

    PYTHONPATH=. python -m src.integrations.robinhood_client --probe
    PYTHONPATH=. python -m src.integrations.robinhood_client --portfolio
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from .media_sources import load_env_from_dotenv_file

_LOG = "[robinhood]"


class RobinhoodError(RuntimeError):
    """Login, import, or API failure."""


def _require_env(*keys: str) -> dict[str, str]:
    missing = [k for k in keys if not (os.environ.get(k) or "").strip()]
    if missing:
        raise RobinhoodError(f"missing env: {', '.join(missing)} (see .env.example)")
    return {k: (os.environ.get(k) or "").strip() for k in keys}


def _import_rh():
    try:
        import robin_stocks.robinhood as rh  # type: ignore[import-untyped]
    except ImportError as e:
        raise RobinhoodError(
            "robin-stocks not installed — pip install -r requirements-broker-agent.txt"
        ) from e
    return rh


def _mfa_code() -> str | None:
    secret = (os.environ.get("ROBINHOOD_MFA_SECRET") or "").strip()
    if not secret:
        return None
    try:
        import pyotp  # type: ignore[import-untyped]
    except ImportError as e:
        raise RobinhoodError("pyotp not installed (required when ROBINHOOD_MFA_SECRET is set)") from e
    return pyotp.TOTP(secret).now()


def probe(*, live: bool = False) -> dict[str, Any]:
    """Check credentials and optional live login."""
    load_env_from_dotenv_file()
    out: dict[str, Any] = {
        "broker": "robinhood",
        "package": "robin-stocks",
        "ready": False,
        "live": live,
    }
    try:
        _import_rh()
        out["package_installed"] = True
    except RobinhoodError as e:
        out["package_installed"] = False
        out["error"] = str(e)
        return out

    creds = {}
    for key in ("ROBINHOOD_USERNAME", "ROBINHOOD_PASSWORD", "ROBINHOOD_MFA_SECRET"):
        creds[key] = bool((os.environ.get(key) or "").strip())
    out["credentials"] = creds
    if not creds["ROBINHOOD_USERNAME"] or not creds["ROBINHOOD_PASSWORD"]:
        out["error"] = "ROBINHOOD_USERNAME and ROBINHOOD_PASSWORD required"
        return out

    if not live:
        out["ready"] = True
        out["note"] = "credentials present; use --live to test login"
        return out

    try:
        login_result = login()
        out["ready"] = bool(login_result.get("ok"))
        out["login"] = {k: v for k, v in login_result.items() if k != "raw"}
    except RobinhoodError as e:
        out["error"] = str(e)
    return out


def login() -> dict[str, Any]:
    """Authenticate with Robinhood; returns session metadata (no secrets)."""
    load_env_from_dotenv_file()
    env = _require_env("ROBINHOOD_USERNAME", "ROBINHOOD_PASSWORD")
    rh = _import_rh()
    mfa = _mfa_code()
    try:
        raw = rh.login(
            env["ROBINHOOD_USERNAME"],
            env["ROBINHOOD_PASSWORD"],
            mfa_code=mfa,
            store_session=True,
        )
    except Exception as e:  # noqa: BLE001
        raise RobinhoodError(f"login failed: {e}") from e
    if not raw:
        raise RobinhoodError("login returned empty response")
    if isinstance(raw, dict) and raw.get("detail"):
        raise RobinhoodError(f"login rejected: {raw.get('detail')}")
    expires = None
    if isinstance(raw, dict):
        expires = raw.get("expires_in")
    return {
        "ok": True,
        "mfa_used": bool(mfa),
        "expires_in": expires,
        "raw_keys": sorted(raw.keys()) if isinstance(raw, dict) else [],
    }


def _ensure_login() -> None:
    probe_live = probe(live=False)
    if not probe_live.get("package_installed"):
        raise RobinhoodError(str(probe_live.get("error") or "package missing"))
    login()


def _safe_float(v: Any) -> float | None:
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def get_portfolio() -> dict[str, Any]:
    """Holdings + account summary."""
    _ensure_login()
    rh = _import_rh()
    holdings_raw = rh.build_holdings() or {}
    positions: list[dict[str, Any]] = []
    for symbol, row in sorted(holdings_raw.items()):
        if not isinstance(row, dict):
            continue
        qty = _safe_float(row.get("quantity")) or 0.0
        if qty <= 0:
            continue
        avg = _safe_float(row.get("average_buy_price"))
        equity = _safe_float(row.get("equity"))
        positions.append(
            {
                "symbol": str(symbol).upper(),
                "quantity": qty,
                "average_cost": avg,
                "equity": equity,
                "percent_change": _safe_float(row.get("percent_change")),
                "type": row.get("type") or "stock",
            }
        )

    profile: dict[str, Any] = {}
    try:
        profile = rh.load_account_profile() or {}
    except Exception:  # noqa: BLE001
        profile = {}

    equity = _safe_float(profile.get("equity"))
    cash = _safe_float(profile.get("cash"))
    return {
        "broker": "robinhood",
        "positions": positions,
        "position_count": len(positions),
        "account": {
            "equity": equity,
            "cash": cash,
            "portfolio_cash": _safe_float(profile.get("portfolio_cash")),
            "buying_power": _safe_float(profile.get("buying_power")),
        },
    }


def get_quotes(symbols: list[str]) -> list[dict[str, Any]]:
    _ensure_login()
    rh = _import_rh()
    clean = [s.strip().upper() for s in symbols if s.strip()]
    if not clean:
        return []
    try:
        rows = rh.get_quotes(clean) or []
    except Exception as e:  # noqa: BLE001
        raise RobinhoodError(f"get_quotes failed: {e}") from e
    out: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        sym = (row.get("symbol") or "").strip().upper()
        out.append(
            {
                "symbol": sym,
                "last_trade_price": _safe_float(row.get("last_trade_price")),
                "bid_price": _safe_float(row.get("bid_price")),
                "ask_price": _safe_float(row.get("ask_price")),
                "previous_close": _safe_float(row.get("previous_close")),
                "updated_at": row.get("updated_at"),
            }
        )
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Robinhood client (robin-stocks)")
    ap.add_argument("--probe", action="store_true", help="Check package + credentials")
    ap.add_argument("--live", action="store_true", help="With --probe, attempt login")
    ap.add_argument("--portfolio", action="store_true", help="Fetch holdings")
    ap.add_argument("--quotes", help="Comma-separated symbols")
    args = ap.parse_args(argv)

    if args.probe:
        print(json.dumps(probe(live=args.live), indent=2))
        return 0
    if args.portfolio:
        print(json.dumps(get_portfolio(), indent=2))
        return 0
    if args.quotes:
        syms = [s.strip() for s in args.quotes.split(",") if s.strip()]
        print(json.dumps(get_quotes(syms), indent=2))
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
