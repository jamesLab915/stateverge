#!/usr/bin/env python3
"""StatevergeCN Topic Brain report — the human-facing surface for S/A/B/IGNORE
grading. Read-only by default; pass --run to grade any ungraded candidates first."""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from stateverge.cn_news import db  # noqa: E402
from stateverge.cn_news.decision import router  # noqa: E402

GRADE_EMOJI = {"S": "🔥", "A": "🟠", "B": "🟡", "IGNORE": "⚪"}


def main() -> int:
    run_first = "--run" in sys.argv
    db.init_db()
    with db.connect() as con:
        if run_first:
            candidates = con.execute(
                """
                SELECT e.event_id FROM events e
                LEFT JOIN event_decisions ed ON ed.event_id = e.event_id
                WHERE e.status != 'WATCHING' AND ed.id IS NULL
                """
            ).fetchall()
            print(f"Grading {len(candidates)} ungraded event(s)...")
            for row in candidates:
                router.evaluate(con, row["event_id"])

        rows = con.execute(
            """
            SELECT ed.*, e.title FROM event_decisions ed
            JOIN events e ON e.event_id = ed.event_id
            WHERE ed.grade != 'IGNORE'
            ORDER BY
              CASE ed.grade WHEN 'S' THEN 0 WHEN 'A' THEN 1 WHEN 'B' THEN 2 ELSE 3 END,
              ed.importance DESC
            """
        ).fetchall()

        if not rows:
            print("No S/A/B graded candidates right now.")
            return 0

        for r in rows:
            emoji = GRADE_EMOJI.get(r["grade"], "")
            print(f"\n{emoji} [{r['grade']}] {r['title'][:90]}")
            print(f"   重要性 {r['importance']} · 中文价值 {r['cn_audience_value']} · "
                  f"原创空间 {r['original_angle_available']} · 置信度 {r['confidence']} · {r['event_type']}")
            flags = []
            if r["is_breaking"]:
                flags.append("突发")
            if r["needs_second_source"]:
                flags.append("需要第二信源")
            if r["contains_unverified_claim"]:
                flags.append("含未证实信息")
            if r["suitable_for_video"]:
                flags.append("适合视频")
            if r["suitable_for_thread"]:
                flags.append("适合Thread")
            if flags:
                print(f"   [{' · '.join(flags)}]")
            print(f"   建议角度：{r['suggested_angle']}")
            print(f"   理由：{r['reason']}")
            print(f"   event_id={r['event_id']}")

        total_cost = con.execute(
            "SELECT SUM(estimated_cost_usd) FROM event_decisions WHERE date(created_at) = date('now')"
        ).fetchone()[0] or 0.0
        print(f"\n今日Topic Brain花费：${total_cost:.4f}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
