"""SQLite authoritative state for Autonomous OS."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from stateverge.autonomous.states import can_transition

SCHEMA = """
CREATE TABLE IF NOT EXISTS assets (
  asset_id TEXT PRIMARY KEY,
  path TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL,
  size_bytes INTEGER,
  duration_sec REAL,
  fps REAL,
  width INTEGER,
  height INTEGER,
  codec TEXT,
  content_class TEXT,
  production_type TEXT,
  value_score REAL,
  quality_score REAL,
  strategy_version TEXT,
  experiment_id TEXT,
  edit_plan_path TEXT,
  render_path TEXT,
  youtube_video_id TEXT,
  error TEXT,
  meta_json TEXT,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_assets_status ON assets(status);
CREATE INDEX IF NOT EXISTS idx_assets_yt ON assets(youtube_video_id);

CREATE TABLE IF NOT EXISTS agent_runs (
  run_id TEXT PRIMARY KEY,
  agent_name TEXT NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  ok INTEGER,
  detail_json TEXT
);

CREATE TABLE IF NOT EXISTS system_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  kind TEXT NOT NULL,
  asset_id TEXT,
  message TEXT,
  payload_json TEXT
);

CREATE TABLE IF NOT EXISTS analytics_snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  youtube_video_id TEXT NOT NULL,
  asset_id TEXT,
  window TEXT NOT NULL,
  views INTEGER,
  ctr REAL,
  retention REAL,
  watch_time_hours REAL,
  raw_json TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS experiments (
  experiment_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  status TEXT NOT NULL,
  hypothesis TEXT,
  config_json TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS hypotheses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  text TEXT NOT NULL,
  status TEXT NOT NULL,
  evidence_json TEXT,
  created_at TEXT NOT NULL
);
"""


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


class AutonomousDB:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _init(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            conn.commit()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.path), timeout=60)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            yield conn
        finally:
            conn.close()

    def upsert_discovered(
        self,
        *,
        asset_id: str,
        path: str,
        size_bytes: int | None = None,
        meta: dict[str, Any] | None = None,
    ) -> bool:
        """Insert if new. Returns True if inserted."""
        now = _utc()
        with self.connect() as conn:
            cur = conn.execute("SELECT asset_id FROM assets WHERE path=?", (path,))
            if cur.fetchone():
                return False
            conn.execute(
                """
                INSERT INTO assets(asset_id, path, status, size_bytes, meta_json, created_at, updated_at)
                VALUES(?,?,?,?,?,?,?)
                """,
                (asset_id, path, "DISCOVERED", size_bytes, json.dumps(meta or {}), now, now),
            )
            self._event(conn, "discovered", asset_id, path)
            conn.commit()
            return True

    def get(self, asset_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM assets WHERE asset_id=?", (asset_id,)).fetchone()
            return dict(row) if row else None

    def get_by_path(self, path: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM assets WHERE path=?", (path,)).fetchone()
            return dict(row) if row else None

    def list_by_status(self, status: str, *, limit: int = 50) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM assets WHERE status=? ORDER BY updated_at ASC LIMIT ?",
                (status, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def transition(
        self,
        asset_id: str,
        new_status: str,
        *,
        fields: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        with self.connect() as conn:
            row = conn.execute("SELECT status, version FROM assets WHERE asset_id=?", (asset_id,)).fetchone()
            if not row:
                raise KeyError(asset_id)
            old = str(row["status"])
            if not can_transition(old, new_status):
                raise ValueError(f"illegal_transition:{old}->{new_status}")
            sets = ["status=?", "updated_at=?", "version=version+1"]
            vals: list[Any] = [new_status, _utc()]
            if error is not None:
                sets.append("error=?")
                vals.append(error)
            elif new_status not in ("ERROR", "NEEDS_ATTENTION"):
                sets.append("error=NULL")
            for k, v in (fields or {}).items():
                if k in (
                    "duration_sec", "fps", "width", "height", "codec", "size_bytes",
                    "content_class", "production_type", "value_score", "quality_score",
                    "strategy_version", "experiment_id", "edit_plan_path", "render_path",
                    "youtube_video_id", "meta_json",
                ):
                    sets.append(f"{k}=?")
                    vals.append(v if k != "meta_json" or isinstance(v, str) else json.dumps(v))
            vals.append(asset_id)
            conn.execute(f"UPDATE assets SET {', '.join(sets)} WHERE asset_id=?", vals)
            self._event(conn, "transition", asset_id, f"{old}->{new_status}")
            conn.commit()

    def _event(self, conn: sqlite3.Connection, kind: str, asset_id: str | None, message: str) -> None:
        conn.execute(
            "INSERT INTO system_events(ts, kind, asset_id, message) VALUES(?,?,?,?)",
            (_utc(), kind, asset_id, message),
        )

    def event(self, kind: str, message: str, *, asset_id: str | None = None, payload: dict | None = None) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO system_events(ts, kind, asset_id, message, payload_json) VALUES(?,?,?,?,?)",
                (_utc(), kind, asset_id, message, json.dumps(payload or {})),
            )
            conn.commit()

    def counts_by_status(self) -> dict[str, int]:
        with self.connect() as conn:
            rows = conn.execute("SELECT status, COUNT(*) AS n FROM assets GROUP BY status").fetchall()
            return {str(r["status"]): int(r["n"]) for r in rows}

    def record_analytics(
        self,
        *,
        youtube_video_id: str,
        asset_id: str | None,
        window: str,
        views: int | None,
        ctr: float | None,
        retention: float | None,
        raw: dict[str, Any] | None = None,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO analytics_snapshots(
                  youtube_video_id, asset_id, window, views, ctr, retention, raw_json, created_at
                ) VALUES(?,?,?,?,?,?,?,?)
                """,
                (
                    youtube_video_id,
                    asset_id,
                    window,
                    views,
                    ctr,
                    retention,
                    json.dumps(raw or {}),
                    _utc(),
                ),
            )
            conn.commit()
