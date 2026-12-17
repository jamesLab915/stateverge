"""Phase 3 — rule-based fact/risk lint + draft persistence.

This is the automated half of the SOP checklist from the playbook. It does
not replace human review — it just catches the mechanical stuff (banned
absolutist phrasing, missing fields, low-confidence events without a
warning) before a draft ever reaches NEEDS_REVIEW.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone

from stateverge.cn_news.states import can_transition

BANNED_PHRASES = (
    "这证明美国将要", "必然导致", "彻底改变了", "这标志着美国", "美国已经决定",
    "这意味着美国政府将", "毫无疑问地", "这充分说明",
)

REQUIRED_FIELDS = (
    "WHAT_HAPPENED", "WHAT_IS_CONFIRMED", "WHAT_EXISTED_BEFORE",
    "WHAT_ACTUALLY_CHANGED", "WHAT_DID_NOT_CHANGE", "WHY_IT_MATTERS",
    "CN_CONTEXT", "WHAT_TO_WATCH_NEXT", "SOURCE_EVIDENCE", "CONFIDENCE",
)


def lint(fields: dict) -> list[str]:
    """Returns a list of problems. Empty list = passed the automated checks."""
    problems: list[str] = []

    for f in REQUIRED_FIELDS:
        if not (fields.get(f) or "").strip():
            problems.append(f"missing_field:{f}")

    cn_context = fields.get("CN_CONTEXT", "")
    for phrase in BANNED_PHRASES:
        if phrase in cn_context:
            problems.append(f"banned_phrase:{phrase}")

    confidence = fields.get("CONFIDENCE", "").lower()
    if confidence not in ("low", "medium", "high"):
        problems.append(f"invalid_confidence:{confidence}")
    if confidence == "low" and "⚠" not in fields.get("WHAT_IS_CONFIRMED", ""):
        problems.append("low_confidence_missing_warning_marker")

    existed_before = fields.get("WHAT_EXISTED_BEFORE", "")
    if not existed_before.strip():
        problems.append("missing_field:WHAT_EXISTED_BEFORE")

    return problems


def insert_draft(con: sqlite3.Connection, *, event_id: str, fields: dict, lint_problems: list[str]) -> str:
    draft_id = uuid.uuid4().hex[:16]
    now = datetime.now(timezone.utc).isoformat()
    status = "NEEDS_REVIEW"

    # The event itself stops at DRAFTING — NEEDS_REVIEW/APPROVED/REJECTED are
    # states the *draft* row moves through, tracked in drafts.status instead.
    cur = con.execute("SELECT status FROM events WHERE event_id = ?", (event_id,)).fetchone()
    if cur and can_transition(cur["status"], "DRAFTING"):
        con.execute("UPDATE events SET status = 'DRAFTING', updated_at = ? WHERE event_id = ?", (now, event_id))

    con.execute(
        """
        INSERT INTO drafts (
          draft_id, event_id, kind, what_happened, what_is_confirmed, what_existed_before,
          what_actually_changed, what_did_not_change, why_it_matters, cn_context,
          what_to_watch_next, source_evidence, confidence, status, created_at
        ) VALUES (?, ?, 'standard', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            draft_id, event_id,
            fields.get("WHAT_HAPPENED", ""), fields.get("WHAT_IS_CONFIRMED", ""),
            fields.get("WHAT_EXISTED_BEFORE", ""), fields.get("WHAT_ACTUALLY_CHANGED", ""),
            fields.get("WHAT_DID_NOT_CHANGE", ""), fields.get("WHY_IT_MATTERS", ""),
            fields.get("CN_CONTEXT", ""), fields.get("WHAT_TO_WATCH_NEXT", ""),
            fields.get("SOURCE_EVIDENCE", ""), fields.get("CONFIDENCE", ""),
            "NEEDS_LINT_FIX" if lint_problems else status, now,
        ),
    )
    return draft_id
