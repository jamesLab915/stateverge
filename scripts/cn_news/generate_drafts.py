#!/usr/bin/env python3
"""Phase 3 — generate drafts for events at READY_FOR_LLM that don't have one yet.

No auto-publish. Every draft lands as NEEDS_REVIEW (or NEEDS_LINT_FIX if the
automated checklist caught a problem) for a human to read in this terminal
output and decide: approve / edit / discard.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from stateverge.cn_news import db, draft, summarize  # noqa: E402

SOFT_LIMIT = 3.0
HARD_STOP = 5.0


def main() -> int:
    db.init_db()
    with db.connect() as con:
        candidates = con.execute(
            """
            SELECT e.event_id, e.title FROM events e
            LEFT JOIN drafts d ON d.event_id = e.event_id
            WHERE e.status = 'READY_FOR_LLM' AND d.draft_id IS NULL
            ORDER BY e.heat_score DESC
            """
        ).fetchall()

        if not candidates:
            print("No READY_FOR_LLM events without an existing draft. Nothing to do.")
            return 0

        print(f"{len(candidates)} candidate(s) for drafting.\n")

        for row in candidates:
            spent = summarize.today_spend(con)
            if spent >= HARD_STOP:
                print(f"HARD STOP: today's spend ${spent:.2f} >= ${HARD_STOP}. Stopping.")
                break

            print(f"=== {row['title'][:90]} ===")
            fields = summarize.summarize_event(
                con, event_id=row["event_id"], title=row["title"],
                soft_limit=SOFT_LIMIT, hard_stop=HARD_STOP,
            )
            if fields is None or fields.get("_blocked"):
                print(f"  SKIPPED: {fields.get('reason') if fields else 'unknown'}\n")
                continue

            problems = draft.lint(fields)
            draft_id = draft.insert_draft(con, event_id=row["event_id"], fields=fields, lint_problems=problems)

            status = "NEEDS_LINT_FIX" if problems else "NEEDS_REVIEW"
            print(f"  draft_id={draft_id} status={status} cost=${fields.get('_cost_usd', 0):.5f}")
            if problems:
                print(f"  LINT PROBLEMS: {problems}")
            print(f"  WHAT_HAPPENED: {fields.get('WHAT_HAPPENED', '')[:200]}")
            print(f"  WHAT_EXISTED_BEFORE: {fields.get('WHAT_EXISTED_BEFORE', '')[:200]}")
            print(f"  WHAT_ACTUALLY_CHANGED: {fields.get('WHAT_ACTUALLY_CHANGED', '')[:200]}")
            print(f"  CONFIDENCE: {fields.get('CONFIDENCE', '')}")
            print()

        total_spent = summarize.today_spend(con)
        print(f"Today's total LLM spend so far: ${total_spent:.4f}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
