"""SQLite authoritative state for StatevergeCN (Phase 1: ingest / dedup / source health)."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from stateverge.cn_news.states import can_transition

DEFAULT_DB_PATH = Path.home() / "StateVerge" / "data" / "cn_news" / "db" / "cn_news.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
  source_id TEXT PRIMARY KEY,
  tier INTEGER NOT NULL,
  type TEXT NOT NULL,              -- rss | x_user
  name TEXT NOT NULL,
  url_or_handle TEXT NOT NULL,
  weight REAL NOT NULL,
  active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS raw_items (
  item_id TEXT PRIMARY KEY,        -- sha256(source_id + url/guid)
  source_id TEXT NOT NULL,
  url TEXT,
  title TEXT,
  text TEXT,
  author TEXT,
  published_at TEXT,
  fetched_at TEXT NOT NULL,
  content_hash TEXT NOT NULL,      -- for cross-source dedup on near-identical text
  event_id TEXT,
  FOREIGN KEY(source_id) REFERENCES sources(source_id)
);
CREATE INDEX IF NOT EXISTS idx_raw_items_event ON raw_items(event_id);
CREATE INDEX IF NOT EXISTS idx_raw_items_hash ON raw_items(content_hash);
CREATE INDEX IF NOT EXISTS idx_raw_items_published ON raw_items(published_at);

CREATE TABLE IF NOT EXISTS events (
  event_id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  status TEXT NOT NULL,
  heat_score REAL NOT NULL DEFAULT 0,
  source_count INTEGER NOT NULL DEFAULT 0,
  tier1_or_tier2_count INTEGER NOT NULL DEFAULT 0,
  verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
  storyline_id TEXT,
  first_seen_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  meta_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_status ON events(status);
CREATE INDEX IF NOT EXISTS idx_events_heat ON events(heat_score);
CREATE INDEX IF NOT EXISTS idx_events_storyline ON events(storyline_id);

-- A storyline is a long-running narrative thread (weeks/months), not a single
-- event. Many events attach to one storyline over time so the account can
-- publish "how this thread has moved" updates, not just isolated news.
CREATE TABLE IF NOT EXISTS storylines (
  storyline_id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  chain_json TEXT NOT NULL,        -- ordered list of stage labels, e.g. the causal chain
  description TEXT,
  keywords_json TEXT NOT NULL,     -- keyword list used for Phase-1 rule-based tagging
  status TEXT NOT NULL DEFAULT 'ACTIVE',   -- ACTIVE | PAUSED | CLOSED
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

-- Reserved for Phase 3+ (draft generation). Not written to in Phase 1.
CREATE TABLE IF NOT EXISTS drafts (
  draft_id TEXT PRIMARY KEY,
  event_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  what_happened TEXT,
  what_is_confirmed TEXT,
  what_existed_before TEXT,
  what_actually_changed TEXT,
  what_did_not_change TEXT,
  why_it_matters TEXT,
  cn_context TEXT,
  what_to_watch_next TEXT,
  source_evidence TEXT,
  confidence TEXT,
  status TEXT NOT NULL DEFAULT 'NEEDS_REVIEW',
  created_at TEXT NOT NULL,
  FOREIGN KEY(event_id) REFERENCES events(event_id)
);

-- Reserved for Phase 4+ (publish). Not written to in Phase 1.
CREATE TABLE IF NOT EXISTS posts (
  post_id TEXT PRIMARY KEY,
  draft_id TEXT NOT NULL,
  event_id TEXT NOT NULL,
  x_tweet_id TEXT,
  posted_at TEXT,
  FOREIGN KEY(draft_id) REFERENCES drafts(draft_id)
);

CREATE TABLE IF NOT EXISTS source_health (
  source_id TEXT NOT NULL,
  checked_at TEXT NOT NULL,
  ok INTEGER NOT NULL,
  http_status INTEGER,
  items_fetched INTEGER NOT NULL DEFAULT 0,
  error TEXT,
  PRIMARY KEY (source_id, checked_at)
);

-- State race snapshots — separate from the standard 10-field event draft.
-- near_term_status/data_as_of/basis are about NEWS-narrative "who looks
-- ahead", explicitly NOT a polling average (V1 has no poll data source yet).
-- historical_lean is stable pre-cutoff knowledge, safe for the LLM to state
-- directly. freshness_tier is computed in Python from real timestamps, never
-- self-reported by the model.
CREATE TABLE IF NOT EXISTS race_snapshots (
  snapshot_id TEXT PRIMARY KEY,
  state TEXT NOT NULL,
  race_type TEXT NOT NULL,          -- senate | governor | house
  candidate_r TEXT,
  candidate_d TEXT,
  near_term_status TEXT,
  data_as_of TEXT,                  -- YYYY-MM-DD of the most recent evidence, or '' if none
  basis TEXT,                       -- media_narrative (V1) | poll_average (V1.5+)
  freshness_tier TEXT NOT NULL,     -- A (<=7d) | B (8-30d) | C (>30d or no data)
  historical_lean TEXT,
  whats_new TEXT,
  status TEXT NOT NULL DEFAULT 'NEEDS_REVIEW',
  created_at TEXT NOT NULL
);

-- Topic Brain (S/A/B/IGNORE triage) — advisory only, append-only history.
-- Writing a row here never changes events/drafts/posts; it's read by humans
-- (via scripts/cn_news/topic_brain_report.py), not acted on automatically.
CREATE TABLE IF NOT EXISTS event_decisions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id TEXT NOT NULL,
  grade TEXT NOT NULL,               -- S | A | B | IGNORE
  reason TEXT,
  importance REAL,
  confidence REAL,
  cn_audience_value REAL,
  original_angle_available REAL,
  event_type TEXT,
  is_breaking INTEGER,
  is_duplicate INTEGER,
  needs_second_source INTEGER,
  contains_unverified_claim INTEGER,
  suitable_for_video INTEGER,
  suitable_for_thread INTEGER,
  suggested_angle TEXT,
  model TEXT,
  latency_ms INTEGER,
  estimated_cost_usd REAL,
  status TEXT NOT NULL DEFAULT 'OK',  -- OK | FALLBACK_DISABLED | FALLBACK_ERROR
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_event_decisions_event ON event_decisions(event_id);
CREATE INDEX IF NOT EXISTS idx_event_decisions_grade ON event_decisions(grade);

CREATE TABLE IF NOT EXISTS llm_spend (
  day TEXT PRIMARY KEY,             -- YYYY-MM-DD
  usd_spent REAL NOT NULL DEFAULT 0,
  calls_made INTEGER NOT NULL DEFAULT 0
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = db_path or DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
    finally:
        # Commit whatever succeeded even if the `with` block later raised for
        # an unrelated reason (e.g. a formatting bug after a valid insert) —
        # the old commit-only-on-clean-exit version silently discarded good
        # writes whenever anything downstream in the same block failed.
        try:
            con.commit()
        finally:
            con.close()


def init_db(db_path: Path | None = None) -> None:
    with connect(db_path) as con:
        # migration: events.storyline_id was added after the table already existed
        # on disk for some installs — CREATE TABLE IF NOT EXISTS won't backfill it,
        # and the schema's own CREATE INDEX on that column would fail if it's
        # missing, so this must run before executescript(SCHEMA) below.
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "events" in tables:
            cols = {r[1] for r in con.execute("PRAGMA table_info(events)")}
            if "storyline_id" not in cols:
                con.execute("ALTER TABLE events ADD COLUMN storyline_id TEXT")
        con.executescript(SCHEMA)


def upsert_storyline(con: sqlite3.Connection, *, storyline_id: str, title: str,
                      chain: list[str], description: str, keyword_groups: list[list[str]]) -> None:
    """keyword_groups: AND-of-ORs — an event must hit >=1 term from EVERY group
    to tag as this storyline (e.g. a Trump/MAGA/GOP term AND an election/Congress
    term), so a lone mention of 'Trump' in an unrelated story doesn't match."""
    con.execute(
        """
        INSERT INTO storylines (storyline_id, title, chain_json, description, keywords_json, status, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, 'ACTIVE', ?, ?)
        ON CONFLICT(storyline_id) DO UPDATE SET
          title=excluded.title, chain_json=excluded.chain_json,
          description=excluded.description, keywords_json=excluded.keywords_json,
          updated_at=excluded.updated_at
        """,
        (storyline_id, title, json.dumps(chain, ensure_ascii=False), description,
         json.dumps(keyword_groups, ensure_ascii=False), _now(), _now()),
    )


def active_storylines(con: sqlite3.Connection) -> list[sqlite3.Row]:
    return con.execute("SELECT * FROM storylines WHERE status = 'ACTIVE'").fetchall()


def tag_event_storyline(con: sqlite3.Connection, *, event_id: str, storyline_id: str) -> None:
    con.execute(
        "UPDATE events SET storyline_id = ?, updated_at = ? WHERE event_id = ?",
        (storyline_id, _now(), event_id),
    )


def upsert_source(con: sqlite3.Connection, *, source_id: str, tier: int, type_: str,
                   name: str, url_or_handle: str, weight: float, active: bool = True) -> None:
    con.execute(
        """
        INSERT INTO sources (source_id, tier, type, name, url_or_handle, weight, active)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(source_id) DO UPDATE SET
          tier=excluded.tier, type=excluded.type, name=excluded.name,
          url_or_handle=excluded.url_or_handle, weight=excluded.weight, active=excluded.active
        """,
        (source_id, tier, type_, name, url_or_handle, weight, int(active)),
    )


def item_exists(con: sqlite3.Connection, item_id: str) -> bool:
    row = con.execute("SELECT 1 FROM raw_items WHERE item_id = ?", (item_id,)).fetchone()
    return row is not None


def insert_raw_item(con: sqlite3.Connection, *, item_id: str, source_id: str, url: str,
                     title: str, text: str, author: str, published_at: str,
                     content_hash: str) -> None:
    con.execute(
        """
        INSERT OR IGNORE INTO raw_items
          (item_id, source_id, url, title, text, author, published_at, fetched_at, content_hash)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (item_id, source_id, url, title, text, author, published_at, _now(), content_hash),
    )


def record_source_health(con: sqlite3.Connection, *, source_id: str, ok: bool,
                          http_status: int | None, items_fetched: int, error: str = "") -> None:
    con.execute(
        """
        INSERT INTO source_health (source_id, checked_at, ok, http_status, items_fetched, error)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (source_id, _now(), int(ok), http_status, items_fetched, error),
    )


def get_or_create_event(con: sqlite3.Connection, *, event_id: str, title: str) -> None:
    row = con.execute("SELECT 1 FROM events WHERE event_id = ?", (event_id,)).fetchone()
    if row is None:
        con.execute(
            """
            INSERT INTO events (event_id, title, status, first_seen_at, updated_at, meta_json)
            VALUES (?, ?, 'DETECTED', ?, ?, '{}')
            """,
            (event_id, title, _now(), _now()),
        )


def update_event_heat(con: sqlite3.Connection, *, event_id: str, heat_score: float,
                       source_count: int, tier1_or_tier2_count: int, new_status: str) -> None:
    cur = con.execute("SELECT status FROM events WHERE event_id = ?", (event_id,)).fetchone()
    if cur is None:
        return
    current = cur["status"]
    target = new_status if can_transition(current, new_status) else current
    con.execute(
        """
        UPDATE events
        SET heat_score=?, source_count=?, tier1_or_tier2_count=?, status=?, updated_at=?
        WHERE event_id=?
        """,
        (heat_score, source_count, tier1_or_tier2_count, target, _now(), event_id),
    )
