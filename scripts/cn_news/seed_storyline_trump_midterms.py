#!/usr/bin/env python3
"""Register the 'Trump media influence -> 2027 Congress' storyline and do a
first rule-based tagging pass over already-ingested events.

Phase 1 has no LLM, so tagging here is a keyword heuristic: an event must hit
at least one Trump/MAGA/GOP term AND one election/Congress term. That's a
first pass, not a final call — meant to be reviewed, not trusted blindly.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from stateverge.cn_news import db, storylines  # noqa: E402

STORYLINE_ID = "trump_media_to_2027_congress"

CHAIN = [
    "特朗普的媒体影响力",
    "MAGA动员能力",
    "共和党候选人去特朗普化",
    "中期选举结果",
    "2027国会格局",
]

DESCRIPTION = (
    "追踪特朗普媒体影响力如何传导为MAGA基层动员能力，"
    "共和党候选人在多大程度上与特朗普保持距离或绑定，"
    "这些如何反映在2026中期选举结果里，"
    "最终决定2027年国会控制权——进而影响特朗普政府后续的立法、预算、"
    "调查应对和参议院人事确认能力。"
)

KEYWORD_GROUPS = [
    ["trump", "maga", "gop", "republican"],
    ["midterm", "senate", "house race", "primary", "congress", "election"],
]


def main() -> int:
    db.init_db()
    with db.connect() as con:
        db.upsert_storyline(
            con, storyline_id=STORYLINE_ID, title="特朗普媒体影响力 → 2027国会格局",
            chain=CHAIN, description=DESCRIPTION, keyword_groups=KEYWORD_GROUPS,
        )

        tagged = storylines.tag_new_events(con)

        total_in_storyline = con.execute(
            "SELECT COUNT(*) FROM events WHERE storyline_id = ?", (STORYLINE_ID,)
        ).fetchone()[0]

    print(f"Storyline registered: {STORYLINE_ID}")
    print(f"Newly tagged this pass: {tagged}")
    print(f"Total events in storyline: {total_in_storyline}")

    with db.connect() as con:
        print("\nCurrent members:")
        for row in con.execute(
            "SELECT title, heat_score, status FROM events WHERE storyline_id = ? ORDER BY heat_score DESC",
            (STORYLINE_ID,),
        ):
            print(f"  [{row['status']:<18}] {row['heat_score']:>5} | {row['title'][:80]}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
