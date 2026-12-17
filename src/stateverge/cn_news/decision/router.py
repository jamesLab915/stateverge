"""Orchestrates one event through the Topic Brain. Pure side-observer: reads
the event + its raw_items, asks the brain, grades it, writes one
event_decisions row. Never touches events/drafts/posts.

Safety contract (non-negotiable, per the original JEV spec's fallback rule):
any failure here — missing key, timeout, malformed JSON, network error — must
never stop run_ingest_cycle.py. It degrades to a FALLBACK row and returns.
"""
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timezone

from stateverge.cn_news.decision import brain, thresholds

TOPIC_BRAIN_ENABLED = os.environ.get("TOPIC_BRAIN_ENABLED", "true").lower() != "false"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _build_evidence(con: sqlite3.Connection, event_id: str, limit: int = 6) -> tuple[str, str]:
    rows = con.execute(
        """
        SELECT ri.title, ri.text, s.name AS source_name FROM raw_items ri
        JOIN sources s ON s.source_id = ri.source_id
        WHERE ri.event_id = ? ORDER BY ri.published_at DESC LIMIT ?
        """,
        (event_id, limit),
    ).fetchall()
    if not rows:
        return "", ""
    title = rows[0]["title"]
    blob = "\n\n".join(f"[{r['source_name']}] {r['title']}\n{(r['text'] or '')[:250]}" for r in rows)
    return title, blob


def _write_fallback(con: sqlite3.Connection, *, event_id: str, status: str, reason: str) -> None:
    con.execute(
        """
        INSERT INTO event_decisions (event_id, grade, reason, status, created_at)
        VALUES (?, 'B', ?, ?, ?)
        """,
        (event_id, reason, status, _now()),
    )


def evaluate(con: sqlite3.Connection, event_id: str) -> str:
    """Returns the grade assigned (or 'B' on fallback). Never raises."""
    if not TOPIC_BRAIN_ENABLED or not os.environ.get("OPENAI_API_KEY"):
        _write_fallback(con, event_id=event_id, status="FALLBACK_DISABLED",
                         reason="topic_brain_disabled_or_no_api_key")
        return "B"

    title, evidence_blob = _build_evidence(con, event_id)
    if not title:
        _write_fallback(con, event_id=event_id, status="FALLBACK_ERROR", reason="no_raw_items_for_event")
        return "B"

    try:
        answer = brain.ask(title=title, evidence_blob=evidence_blob)
    except Exception as exc:  # noqa: BLE001 — any failure degrades, never raises
        _write_fallback(con, event_id=event_id, status="FALLBACK_ERROR", reason=f"brain_call_failed: {exc}")
        return "B"

    importance = float(answer.get("importance") or 0)
    confidence = float(answer.get("confidence") or 0)
    cn_value = float(answer.get("cn_audience_value") or 0)
    is_dup = bool(answer.get("is_duplicate"))

    grade_value, grade_reason = thresholds.grade(
        importance=importance, confidence=confidence, cn_audience_value=cn_value, is_duplicate=is_dup,
    )

    con.execute(
        """
        INSERT INTO event_decisions (
          event_id, grade, reason, importance, confidence, cn_audience_value,
          original_angle_available, event_type, is_breaking, is_duplicate,
          needs_second_source, contains_unverified_claim, suitable_for_video,
          suitable_for_thread, suggested_angle, model, latency_ms, estimated_cost_usd,
          status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'OK', ?)
        """,
        (
            event_id, grade_value, answer.get("reason_zh", grade_reason), importance, confidence, cn_value,
            float(answer.get("original_angle_available") or 0), answer.get("event_type", "other"),
            int(bool(answer.get("is_breaking"))), int(is_dup),
            int(bool(answer.get("needs_second_source"))), int(bool(answer.get("contains_unverified_claim"))),
            int(bool(answer.get("suitable_for_video"))), int(bool(answer.get("suitable_for_thread"))),
            answer.get("suggested_angle_zh", ""), answer.get("_model", ""),
            answer.get("_latency_ms", 0), answer.get("_cost_usd", 0.0), _now(),
        ),
    )
    return grade_value
