#!/usr/bin/env python3
"""Translate substantive (non-ceremonial) untranslated Tier-1 official items."""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from stateverge.cn_news import db, format_post, translate_official  # noqa: E402

LIMIT = 5


def main() -> int:
    db.init_db()
    with db.connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS official_translations (
              translation_id TEXT PRIMARY KEY, item_id TEXT NOT NULL,
              title_en TEXT NOT NULL, title_zh TEXT NOT NULL, summary_zh TEXT NOT NULL,
              source_label TEXT NOT NULL DEFAULT '白宫官方文件',
              url TEXT, published_at TEXT, status TEXT NOT NULL DEFAULT 'NEEDS_REVIEW',
              created_at TEXT NOT NULL
            )
        """)
        rows = con.execute("""
            SELECT ri.item_id, ri.title FROM raw_items ri
            JOIN sources s ON s.source_id = ri.source_id
            LEFT JOIN official_translations ot ON ot.item_id = ri.item_id
            WHERE s.tier = 1 AND s.type = 'rss' AND ot.translation_id IS NULL
            ORDER BY ri.published_at DESC
        """).fetchall()

        candidates = [r for r in rows if not translate_official.is_ceremonial(r["title"])][:LIMIT]
        skipped_ceremonial = len(rows) - len([r for r in rows if not translate_official.is_ceremonial(r["title"])])
        print(f"{len(candidates)} substantive item(s) to translate ({skipped_ceremonial} ceremonial skipped)\n")

        for row in candidates:
            fields = translate_official.translate(con, item_id=row["item_id"])
            tid = translate_official.insert_translation(con, fields)
            print(f"=== {fields['title_en'][:80]} ===")
            print(f"  translation_id={tid}  cost=${fields['_cost_usd']:.5f}")
            print(f"  title_zh: {fields.get('title_zh')}")
            print(f"  summary_zh: {fields.get('summary_zh')}")

            t_row = con.execute("SELECT * FROM official_translations WHERE translation_id = ?", (tid,)).fetchone()
            post = format_post.build_official_post_text(t_row)
            print(f"  --- post preview ---\n  {post['tweets'][0]}\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
