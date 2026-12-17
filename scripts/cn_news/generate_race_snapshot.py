#!/usr/bin/env python3
"""Generate one state race snapshot. Usage: generate_race_snapshot.py <state> <senate|governor|house>"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from stateverge.cn_news import db, format_post, race_snapshot  # noqa: E402


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: generate_race_snapshot.py <state> <senate|governor|house>", file=sys.stderr)
        return 2
    state, race_type = sys.argv[1], sys.argv[2]

    db.init_db()
    with db.connect() as con:
        fields = race_snapshot.generate(con, state=state, race_type=race_type)
        problems = race_snapshot.lint(fields)
        snap_id = race_snapshot.insert_snapshot(con, fields, problems)

        print(f"snapshot_id={snap_id}  tier={fields['freshness_tier']}  data_as_of={fields['data_as_of'] or 'N/A'}")
        print(f"cost=${fields['_cost_usd']:.5f}")
        if problems:
            print(f"LINT PROBLEMS: {problems}")
        for k in ("candidate_r", "candidate_d", "near_term_status", "historical_lean", "whats_new"):
            print(f"  {k}: {fields.get(k)}")

        row = con.execute("SELECT * FROM race_snapshots WHERE snapshot_id = ?", (snap_id,)).fetchone()
        post = format_post.build_race_post_text(row)
        print(f"\n--- formatted post ({post['mode']}, weight-checked) ---")
        for t in post["tweets"]:
            print(t)
            print(f"[{len(t)} raw chars]")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
