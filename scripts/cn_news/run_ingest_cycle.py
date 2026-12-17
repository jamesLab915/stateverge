#!/usr/bin/env python3
"""StatevergeCN Phase 1 — one ingest cycle: RSS + X pull, dedup, cluster, heat score.

No LLM calls. No X posting. Meant to run every 3-5 minutes via LaunchAgent
for 24-48h so source quality / heat-scoring can be validated before Phase 2.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from stateverge.cn_news import cluster, db, heat, ingest_rss, ingest_x, storylines  # noqa: E402
from stateverge.cn_news.decision import router as decision_router  # noqa: E402

SOURCES_CONFIG = REPO / "config" / "stateverge_cn_sources_v1.json"
LOG_PATH = REPO / "logs" / "system" / "cn_news_ingest.log"


def log(msg: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def load_sources() -> list[dict]:
    cfg = json.loads(SOURCES_CONFIG.read_text(encoding="utf-8"))
    out = []
    for tier, key in ((1, "tier1_official"), (2, "tier2_media"), (3, "tier3_x_figures")):
        for src in cfg.get(key, []):
            out.append({**src, "tier": tier})
    return out


def main() -> int:
    db.init_db()
    sources = load_sources()

    with db.connect() as con:
        for src in sources:
            db.upsert_source(
                con, source_id=src["id"], tier=src["tier"], type_=src["type"],
                name=src["name"], url_or_handle=src.get("url") or src.get("handle", ""),
                weight=src["weight"],
            )

        total_inserted = 0
        rss_ok, rss_fail, x_ok, x_fail = 0, 0, 0, 0
        for src in sources:
            if src["type"] == "rss":
                ok, n = ingest_rss.fetch_one(con, source_id=src["id"], url=src["url"])
                rss_ok += int(ok)
                rss_fail += int(not ok)
            elif src["type"] == "x_user":
                ok, n = ingest_x.fetch_one(con, source_id=src["id"], handle=src["handle"])
                x_ok += int(ok)
                x_fail += int(not ok)
            else:
                continue
            total_inserted += n

        assigned = cluster.assign_events(con)
        storyline_tagged = storylines.tag_new_events(con)

        band_to_state = {
            "discard_or_watch": "WATCHING",
            "create_event_no_llm": "CANDIDATE",
            "ready_for_llm": "READY_FOR_LLM",
            "high_priority": "READY_FOR_LLM",
        }
        touched_events = con.execute(
            "SELECT DISTINCT event_id FROM raw_items WHERE event_id IS NOT NULL"
        ).fetchall()
        band_counts: dict[str, int] = {}
        for row in touched_events:
            eid = row["event_id"]
            result = heat.compute(con, eid)
            db.update_event_heat(
                con, event_id=eid, heat_score=result["score"],
                source_count=result["source_count"],
                tier1_or_tier2_count=result["tier1_or_tier2_count"],
                new_status=band_to_state[result["band"]],
            )
            band_counts[result["band"]] = band_counts.get(result["band"], 0) + 1

        # Topic Brain: advisory S/A/B/IGNORE grading, only for events that (a)
        # cleared the free rule-based heat gate (>=40, i.e. not WATCHING) and
        # (b) haven't been graded before — one paid call per event, ever, not
        # once per 5-minute cycle. Never allowed to affect routing above.
        graded = {"S": 0, "A": 0, "B": 0, "IGNORE": 0}
        candidates = con.execute(
            """
            SELECT e.event_id FROM events e
            LEFT JOIN event_decisions ed ON ed.event_id = e.event_id
            WHERE e.status != 'WATCHING' AND ed.id IS NULL
            """
        ).fetchall()
        for row in candidates:
            g = decision_router.evaluate(con, row["event_id"])
            graded[g] = graded.get(g, 0) + 1

    log(
        f"RSS ok={rss_ok} fail={rss_fail} | X ok={x_ok} fail={x_fail} | "
        f"new_items={total_inserted} clustered={assigned} storyline_tagged={storyline_tagged} | "
        f"bands={band_counts} | topic_brain_graded={graded}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
