"""Composite scoring: AI strategic, quality, valuation, LEAPS pricing."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .watchlist import SymbolEntry


@dataclass
class LeapsHit:
    underlying: str
    expiration: str
    strike: float
    option_type: str
    ask: float
    bid: float
    otm_pct: float
    dte: int
    open_interest: int = 0
    volume: int = 0
    contract_symbol: str = ""
    spot: float = 0.0


@dataclass
class SymbolScores:
    symbol: str
    ai_trend: str
    tier: str
    catalyst: str
    quality_label: str
    valuation_label: str
    ai_strategic: float
    quality: float
    valuation: float
    leaps_pricing: float
    composite: float
    spot: float | None = None
    drawdown_52w_pct: float | None = None
    market_cap: float | None = None
    leaps: LeapsHit | None = None
    leaps_note: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


def _clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def score_ai_strategic(entry: SymbolEntry) -> float:
    """Tier + bucket — manual narrative lives in watchlist catalyst field."""
    base = 88.0 if entry.tier == "A" else 72.0
    bucket_bonus = {
        "infrastructure": 4,
        "edge_ai": 3,
        "enterprise_agents": 5,
        "cybersecurity": 3,
        "robotics": 2,
        "healthcare_ai": 4,
        "optional": -8,
    }.get(entry.bucket, 0)
    return _clamp(base + bucket_bonus)


def score_quality(
    *,
    market_cap: float | None,
    roe: float | None,
    roic: float | None,
    revenue_growth_yoy: float | None,
    net_income: float | None,
    min_market_cap: float,
) -> tuple[float, str]:
    pts = 0.0
    if market_cap and market_cap >= min_market_cap:
        pts += 25
    elif market_cap and market_cap >= min_market_cap * 0.5:
        pts += 12
    if roe is not None:
        if roe >= 0.20:
            pts += 30
        elif roe >= 0.12:
            pts += 20
        elif roe >= 0.05:
            pts += 10
    if roic is not None and roic >= 0.10:
        pts += 15
    if revenue_growth_yoy is not None:
        if revenue_growth_yoy >= 0.10:
            pts += 15
        elif revenue_growth_yoy >= 0:
            pts += 8
    if net_income is not None and net_income > 0:
        pts += 15
    score = _clamp(pts)
    if score >= 75:
        label = "high"
    elif score >= 50:
        label = "medium"
    else:
        label = "low"
    return score, label


def score_valuation(
    *,
    price: float | None,
    year_high: float | None,
    year_low: float | None,
    min_drawdown_for_value: float,
    max_drawdown_for_hot_exclude: float,
) -> tuple[float, str]:
    """Higher score = more dislocation (off highs), not 'cheap PE' alone."""
    if not price or not year_high or year_high <= 0:
        return 50.0, "unknown"
    drawdown = (year_high - price) / year_high
    if drawdown < max_drawdown_for_hot_exclude:
        return _clamp(35.0 + drawdown * 100), "rich / near highs"
    # Map 20%–60% drawdown → ~50–95 score
    if drawdown < min_drawdown_for_value:
        score = 40.0 + drawdown * 80
        label = "fair"
    elif drawdown < 0.45:
        score = 55.0 + (drawdown - min_drawdown_for_value) * 120
        label = "compressed"
    else:
        score = 75.0 + min((drawdown - 0.45) * 60, 20)
        label = "deeply compressed"
    if year_low and year_low > 0:
        range_pos = (price - year_low) / max(year_high - year_low, 1e-9)
        if range_pos > 0.85:
            score -= 15
            label = "rebounding"
    return _clamp(score), label


def score_leaps_pricing(hit: LeapsHit | None, *, max_ask: float) -> tuple[float, str]:
    if hit is None:
        return 0.0, "no LEAPS ≤ max ask"
    if hit.ask <= 0 or hit.ask > max_ask:
        return 10.0, f"ask {hit.ask:.2f} above cap"
    # Lower ask + adequate OI → higher score
    ask_pts = _clamp((max_ask - hit.ask) / max_ask * 50 + 40)
    oi_pts = 10.0 if hit.open_interest >= 100 else (5.0 if hit.open_interest >= 10 else 0.0)
    otm_pts = min(hit.otm_pct * 30, 25) if hit.otm_pct else 0
    score = _clamp(ask_pts + oi_pts + otm_pts)
    note = f"{hit.option_type[0].upper()} {hit.strike:g} {hit.expiration} ask={hit.ask:.2f} dte={hit.dte}"
    return score, note


def build_composite(
    entry: SymbolEntry,
    *,
    weights: dict[str, float],
    market_cap: float | None,
    roe: float | None,
    roic: float | None,
    revenue_growth_yoy: float | None,
    net_income: float | None,
    price: float | None,
    year_high: float | None,
    year_low: float | None,
    leaps_hit: LeapsHit | None,
    min_market_cap: float,
    min_drawdown_for_value: float,
    max_drawdown_for_hot_exclude: float,
    max_ask: float,
) -> SymbolScores:
    ai = score_ai_strategic(entry)
    qual, qual_label = score_quality(
        market_cap=market_cap,
        roe=roe,
        roic=roic,
        revenue_growth_yoy=revenue_growth_yoy,
        net_income=net_income,
        min_market_cap=min_market_cap,
    )
    val, val_label = score_valuation(
        price=price,
        year_high=year_high,
        year_low=year_low,
        min_drawdown_for_value=min_drawdown_for_value,
        max_drawdown_for_hot_exclude=max_drawdown_for_hot_exclude,
    )
    leaps, leaps_note = score_leaps_pricing(leaps_hit, max_ask=max_ask)
    w = weights
    composite = (
        ai * w.get("ai_strategic", 0.40)
        + qual * w.get("quality", 0.25)
        + val * w.get("valuation", 0.20)
        + leaps * w.get("leaps_pricing", 0.15)
    )
    trend_short = entry.trend_label.split("/")[0].strip()[:40]
    if entry.bucket == "edge_ai" and "edge" in entry.trend_label.lower():
        trend_short = "device AI"
    return SymbolScores(
        symbol=entry.symbol,
        ai_trend=trend_short,
        tier=entry.tier,
        catalyst=entry.catalyst,
        quality_label=qual_label,
        valuation_label=val_label,
        ai_strategic=round(ai, 1),
        quality=round(qual, 1),
        valuation=round(val, 1),
        leaps_pricing=round(leaps, 1),
        composite=round(composite, 1),
        spot=price,
        drawdown_52w_pct=(
            round((year_high - price) / year_high * 100, 1)
            if price and year_high and year_high > 0
            else None
        ),
        market_cap=market_cap,
        leaps=leaps_hit,
        leaps_note=leaps_note,
    )
