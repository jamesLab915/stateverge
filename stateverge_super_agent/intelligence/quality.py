"""Evidence quality scoring — weights from configs/evidence_quality.json."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:
        try:
            return datetime.strptime(value[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except Exception:
            return None


def score_evidence(ev: dict[str, Any], quality_cfg: dict[str, Any], secondary_count: int = 0) -> int:
    auth = quality_cfg.get("SOURCE_AUTHORITY", {})
    authority = int(auth.get(ev.get("source_type"), 8))

    published = _parse_dt(ev.get("published_at"))
    observed = _parse_dt(ev.get("observed_at")) or datetime.now(timezone.utc)
    if published:
        days = max(0, (observed - published).days)
    else:
        days = 60
    rec = quality_cfg.get("RECENCY", {})
    if days <= 7:
        recency = int(rec.get("days_0_7", 25))
    elif days <= 30:
        recency = int(rec.get("days_8_30", 20))
    elif days <= 90:
        recency = int(rec.get("days_31_90", 12))
    else:
        recency = int(rec.get("days_91_plus", 5))

    direct_cfg = quality_cfg.get("DIRECTNESS", {})
    directness = int(direct_cfg.get("primary" if ev.get("primary_source") else "secondary", 8))

    text = (ev.get("relevant_excerpt") or "").lower()
    tech_cfg = quality_cfg.get("TECHNICAL_DETAIL", {})
    technical = int(tech_cfg.get("marketing_only", 2))
    if any(ch.isdigit() for ch in text):
        technical = max(technical, int(tech_cfg.get("has_numbers", 15)))
    if any(k in text for k in ("benchmark", "sota", "fid", "clip", "latency", "tokens/s", "context")):
        technical = max(technical, int(tech_cfg.get("has_benchmark", 10)) + 5)

    corr_cfg = quality_cfg.get("CORROBORATION", {})
    corroboration = min(int(corr_cfg.get("max", 10)), secondary_count * int(corr_cfg.get("per_secondary_source", 5)))

    total = authority + recency + directness + technical + corroboration
    return int(max(0, min(int(quality_cfg.get("max_score", 100)), total)))
