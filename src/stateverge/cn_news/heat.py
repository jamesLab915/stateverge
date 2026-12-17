"""Heat scoring — 0-100, per config/stateverge_cn_sources_v1.json::heat_scoring.

Components (must sum to <=100):
  multi_source_count   30 pts  — how many distinct sources are reporting it
  source_weight        25 pts  — average editorial weight of those sources
  growth_rate          15 pts  — new items in the last 15min vs the 15min before
  freshness            15 pts  — decays as the most recent item ages
  keyword_importance   15 pts  — presence of high-salience terms in titles

Fast-track rule: >=3 independent tier1/tier2 sources within 15-30 minutes
forces the score to at least 60 (READY_FOR_LLM) regardless of engagement.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

from stateverge.cn_news.states import heat_band

HIGH_SALIENCE_TERMS = (
    "executive order", "resign", "resignation", "indict", "indictment", "sanction",
    "tariff", "ceasefire", "strike", "shutdown", "impeach", "verdict", "ruling",
    "fired", "layoff", "acquisition", "merger", "breaking", "emergency", "recall",
)


def _parse_dt(value: str) -> datetime | None:
    if not value:
        return None
    try:
        from dateutil import parser as dtparser  # type: ignore
        return dtparser.parse(value)
    except Exception:  # noqa: BLE001
        return None


def compute(con: sqlite3.Connection, event_id: str) -> dict:
    items = con.execute(
        """
        SELECT ri.title, ri.fetched_at, ri.published_at, s.tier, s.weight, s.source_id
        FROM raw_items ri JOIN sources s ON ri.source_id = s.source_id
        WHERE ri.event_id = ?
        """,
        (event_id,),
    ).fetchall()
    if not items:
        return {"score": 0.0, "source_count": 0, "tier1_or_tier2_count": 0, "fast_track": False}

    distinct_sources = {row["source_id"] for row in items}
    tier12_sources = {row["source_id"] for row in items if row["tier"] in (1, 2)}
    avg_weight = sum(row["weight"] for row in items) / len(items)

    now = datetime.now(timezone.utc)
    fetched_times = []
    for row in items:
        dt = _parse_dt(row["fetched_at"])
        if dt is not None:
            fetched_times.append(dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc))
    fetched_times.sort()

    last_15 = sum(1 for t in fetched_times if now - t <= timedelta(minutes=15))
    prev_15 = sum(1 for t in fetched_times if timedelta(minutes=15) < now - t <= timedelta(minutes=30))
    growth = min(15.0, (last_15 - prev_15) * 3 + last_15 * 1.5) if fetched_times else 0.0
    growth = max(0.0, growth)

    if fetched_times:
        age_min = (now - fetched_times[-1]).total_seconds() / 60
        freshness = max(0.0, 15.0 * (1 - min(age_min, 180) / 180))
    else:
        freshness = 0.0

    titles_blob = " ".join((row["title"] or "").lower() for row in items)
    kw_hits = sum(1 for term in HIGH_SALIENCE_TERMS if term in titles_blob)
    keyword_score = min(15.0, kw_hits * 5)

    multi_source_score = min(30.0, len(distinct_sources) * 6)
    source_weight_score = min(25.0, (avg_weight / 100) * 25)

    score = multi_source_score + source_weight_score + growth + freshness + keyword_score

    # Fast-track: >=3 independent tier1/tier2 sources within a 30-minute span.
    fast_track = False
    if len(tier12_sources) >= 3 and len(fetched_times) >= 3:
        span_min = (fetched_times[-1] - fetched_times[0]).total_seconds() / 60
        if span_min <= 30:
            fast_track = True
            score = max(score, 60.0)

    score = min(100.0, round(score, 1))
    return {
        "score": score,
        "source_count": len(distinct_sources),
        "tier1_or_tier2_count": len(tier12_sources),
        "fast_track": fast_track,
        "band": heat_band(score),
    }
