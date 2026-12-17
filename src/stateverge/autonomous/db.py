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

CREATE TABLE IF NOT EXISTS youtube_uploads (
  upload_id TEXT PRIMARY KEY,
  idempotency_key TEXT NOT NULL UNIQUE,
  asset_id TEXT NOT NULL,
  render_path TEXT,
  render_id TEXT,
  youtube_video_id TEXT,
  strategy_version TEXT,
  experiment_id TEXT,
  metadata_version TEXT,
  privacy_status TEXT,
  status TEXT NOT NULL,
  error TEXT,
  raw_json TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_uploads_asset ON youtube_uploads(asset_id);

CREATE TABLE IF NOT EXISTS youtube_videos (
  youtube_video_id TEXT PRIMARY KEY,
  asset_id TEXT,
  title TEXT,
  published_at TEXT,
  duration_sec REAL,
  privacy_status TEXT,
  legacy_unlinked INTEGER NOT NULL DEFAULT 0,
  data_source TEXT NOT NULL,
  extra_json TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS learning_runs (
  learning_run_id TEXT PRIMARY KEY,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  data_source TEXT NOT NULL,
  n_videos INTEGER,
  observation_json TEXT,
  old_strategy_version TEXT,
  new_strategy_version TEXT,
  ok INTEGER,
  evidence_json TEXT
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
            if conn.execute("SELECT asset_id FROM assets WHERE asset_id=?", (asset_id,)).fetchone():
                return False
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

    def analytics_count(self) -> int:
        with self.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS n FROM analytics_snapshots").fetchone()
            return int(row["n"] if row else 0)

    def force_status(self, asset_id: str, new_status: str, *, error: str | None = None) -> None:
        """Recovery helper — bypasses transition graph (logged)."""
        with self.connect() as conn:
            sets = ["status=?", "updated_at=?", "version=version+1"]
            vals: list[Any] = [new_status, _utc()]
            if error is not None:
                sets.append("error=?")
                vals.append(error)
            vals.append(asset_id)
            conn.execute(f"UPDATE assets SET {', '.join(sets)} WHERE asset_id=?", vals)
            self._event(conn, "force_status", asset_id, new_status)
            conn.commit()

    def get_upload_by_key(self, idempotency_key: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM youtube_uploads WHERE idempotency_key=?",
                (idempotency_key,),
            ).fetchone()
            return dict(row) if row else None

    def record_upload(self, row: dict[str, Any]) -> None:
        now = _utc()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO youtube_uploads(
                  upload_id, idempotency_key, asset_id, render_path, render_id,
                  youtube_video_id, strategy_version, experiment_id, metadata_version,
                  privacy_status, status, error, raw_json, created_at, updated_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(idempotency_key) DO UPDATE SET
                  youtube_video_id=excluded.youtube_video_id,
                  status=excluded.status,
                  error=excluded.error,
                  raw_json=excluded.raw_json,
                  updated_at=excluded.updated_at
                """,
                (
                    row["upload_id"],
                    row["idempotency_key"],
                    row["asset_id"],
                    row.get("render_path"),
                    row.get("render_id"),
                    row.get("youtube_video_id"),
                    row.get("strategy_version"),
                    row.get("experiment_id"),
                    row.get("metadata_version"),
                    row.get("privacy_status"),
                    row["status"],
                    row.get("error"),
                    json.dumps(row.get("raw") or {}),
                    row.get("created_at") or now,
                    now,
                ),
            )
            conn.commit()

    def uploads_today(self) -> int:
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS n FROM youtube_uploads
                WHERE status='success' AND created_at LIKE ?
                """,
                (f"{day}%",),
            ).fetchone()
            return int(row["n"] if row else 0)

    def upsert_youtube_video(
        self,
        *,
        youtube_video_id: str,
        asset_id: str | None,
        title: str | None,
        published_at: str | None,
        duration_sec: float | None,
        privacy_status: str | None,
        legacy_unlinked: bool,
        data_source: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        now = _utc()
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT youtube_video_id, asset_id FROM youtube_videos WHERE youtube_video_id=?",
                (youtube_video_id,),
            ).fetchone()
            if existing:
                aid = asset_id or existing["asset_id"]
                conn.execute(
                    """
                    UPDATE youtube_videos SET
                      asset_id=?, title=?, published_at=?, duration_sec=?, privacy_status=?,
                      legacy_unlinked=?, data_source=?, extra_json=?, updated_at=?
                    WHERE youtube_video_id=?
                    """,
                    (
                        aid,
                        title,
                        published_at,
                        duration_sec,
                        privacy_status,
                        1 if legacy_unlinked and not aid else 0,
                        data_source,
                        json.dumps(extra or {}),
                        now,
                        youtube_video_id,
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO youtube_videos(
                      youtube_video_id, asset_id, title, published_at, duration_sec,
                      privacy_status, legacy_unlinked, data_source, extra_json, created_at, updated_at
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        youtube_video_id,
                        asset_id,
                        title,
                        published_at,
                        duration_sec,
                        privacy_status,
                        1 if legacy_unlinked else 0,
                        data_source,
                        json.dumps(extra or {}),
                        now,
                        now,
                    ),
                )
            conn.commit()

    def list_youtube_videos(self, *, limit: int = 500) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM youtube_videos ORDER BY published_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def record_learning_run(self, row: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO learning_runs(
                  learning_run_id, started_at, finished_at, data_source, n_videos,
                  observation_json, old_strategy_version, new_strategy_version, ok, evidence_json
                ) VALUES(?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    row["learning_run_id"],
                    row["started_at"],
                    row.get("finished_at"),
                    row["data_source"],
                    row.get("n_videos"),
                    json.dumps(row.get("observation") or {}),
                    row.get("old_strategy_version"),
                    row.get("new_strategy_version"),
                    1 if row.get("ok") else 0,
                    json.dumps(row.get("evidence") or {}),
                ),
            )
            conn.commit()

    def latest_learning_run(self) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM learning_runs ORDER BY started_at DESC LIMIT 1"
            ).fetchone()
            return dict(row) if row else None
