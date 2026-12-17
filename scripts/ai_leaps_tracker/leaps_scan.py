"""Scan LEAPS options via yfinance: all contracts matching DTE + ask cap."""

from __future__ import annotations

from datetime import date, datetime, timezone

try:
    from .scores import LeapsHit
except ImportError:
    from scores import LeapsHit


def _parse_exp(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def _dte(exp: date, today: date) -> int:
    return (exp - today).days


def _otm_pct(option_type: str, strike: float, spot: float) -> float:
    if spot <= 0:
        return 0.0
    if option_type == "call":
        return max(0.0, (strike - spot) / spot)
    return max(0.0, (spot - strike) / spot)


def _yf_spot(symbol: str) -> float:
    try:
        import yfinance as yf
    except ImportError:
        return 0.0
    try:
        tk = yf.Ticker(symbol)
        info = tk.fast_info
        p = getattr(info, "last_price", None) or getattr(info, "previous_close", None)
        if p and float(p) > 0:
            return float(p)
    except Exception:
        pass
    try:
        hist = tk.history(period="1d")
        if hist is not None and not hist.empty:
            return float(hist["Close"].iloc[-1])
    except Exception:
        pass
    return 0.0


def _rows_from_chain(
    symbol: str,
    spot: float,
    exp_str: str,
    dte: int,
    frame,
    option_type: str,
    *,
    max_ask: float,
    min_otm_pct: float,
) -> list[LeapsHit]:
    hits: list[LeapsHit] = []
    if frame is None or frame.empty:
        return hits
    for _, row in frame.iterrows():
        try:
            strike = float(row["strike"])
            ask = float(row.get("ask") or 0)
            bid = float(row.get("bid") or 0)
        except (TypeError, ValueError, KeyError):
            continue
        if ask <= 0 or ask > max_ask:
            continue
        otm = _otm_pct(option_type, strike, spot)
        if otm < min_otm_pct:
            continue
        hits.append(
            LeapsHit(
                underlying=symbol,
                expiration=exp_str,
                strike=strike,
                option_type=option_type,
                ask=ask,
                bid=bid,
                otm_pct=round(otm, 4),
                dte=dte,
                open_interest=int(row.get("openInterest") or 0),
                volume=int(row.get("volume") or 0),
                contract_symbol=str(row.get("contractSymbol") or ""),
                spot=spot,
            )
        )
    return hits


def scan_all_leaps(
    symbol: str,
    spot: float | None = None,
    *,
    min_dte: int = 730,
    max_ask: float = 0.05,
    min_otm_pct: float = 0.0,
    calls: bool = True,
    puts: bool = True,
) -> list[LeapsHit]:
    """
    Return every option (calls and/or puts) with DTE >= min_dte and 0 < ask <= max_ask.
    """
    try:
        import yfinance as yf
    except ImportError:
        return []

    if spot is None or spot <= 0:
        spot = _yf_spot(symbol)
    if spot <= 0:
        return []

    today = datetime.now(timezone.utc).date()
    try:
        tk = yf.Ticker(symbol)
        expirations = tk.options or ()
    except Exception:
        return []

    out: list[LeapsHit] = []
    for exp_str in expirations:
        try:
            exp = _parse_exp(exp_str)
        except ValueError:
            continue
        dte = _dte(exp, today)
        if dte < min_dte:
            continue
        try:
            chain = tk.option_chain(exp_str)
        except Exception:
            continue
        if calls:
            out.extend(
                _rows_from_chain(
                    symbol,
                    spot,
                    exp_str,
                    dte,
                    chain.calls,
                    "call",
                    max_ask=max_ask,
                    min_otm_pct=min_otm_pct,
                )
            )
        if puts:
            out.extend(
                _rows_from_chain(
                    symbol,
                    spot,
                    exp_str,
                    dte,
                    chain.puts,
                    "put",
                    max_ask=max_ask,
                    min_otm_pct=min_otm_pct,
                )
            )
    out.sort(key=lambda h: (h.ask, -h.dte, h.strike))
    return out


def scan_leaps_calls(
    symbol: str,
    spot: float,
    *,
    min_dte: int,
    max_ask: float,
    min_otm_pct: float,
) -> LeapsHit | None:
    """Best qualifying LEAPS call (lowest ask) — used by composite daily scorer."""
    hits = scan_all_leaps(
        symbol,
        spot,
        min_dte=min_dte,
        max_ask=max_ask,
        min_otm_pct=min_otm_pct,
        calls=True,
        puts=False,
    )
    if not hits:
        return None
    return min(hits, key=lambda h: h.ask)
