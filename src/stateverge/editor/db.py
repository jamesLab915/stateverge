"""Additive Editor V2 SQLite — never wipes autonomous/geo DBs."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from stateverge.editor.config import db_path

SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_migrations (
  id TEXT PRIMARY KEY,
  applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scene_dna (
  asset_id TEXT NOT NULL,
  segment_id TEXT NOT NULL,
  start_time REAL NOT NULL,
  end_time REAL NOT NULL,
  duration REAL NOT NULL,
  visual_quality REAL,
  sharpness REAL,
  blur REAL,
  shake REAL,
  exposure REAL,
  darkness REAL,
  motion_score REAL,
  vehicle_motion REAL,
  stationary_probability REAL,
  scene_type TEXT,
  weather TEXT,
  day_night TEXT,
  geo_confidence REAL,
  location TEXT,
  borough TEXT,
  road_name TEXT,
  route TEXT,
  direction TEXT,
  ocr_evidence TEXT,
  landmarks TEXT,
  duplicate_similarity REAL,
  continuity_score REAL,
  interest_score REAL,
  technical_score REAL,
  edit_score REAL,
  geo_story_value REAL,
  story_phase TEXT,
  keep_for_continuity INTEGER,
  decision TEXT,
  reasons_json TEXT,
  features_json TEXT,
  model_version TEXT,
  created_at TEXT NOT NULL,
  PRIMARY KEY (asset_id, segment_id)
);
CREATE INDEX IF NOT EXISTS idx_dna_asset ON scene_dna(asset_id);
CREATE INDEX IF NOT EXISTS idx_dna_decision ON scene_dna(decision);

CREATE TABLE IF NOT EXISTS editor_decisions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset_id TEXT NOT NULL,
  segment_id TEXT,
  model_version TEXT,
  ai_decision TEXT,
  human_decision TEXT,
  features_json TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS editor_feedback (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset_id TEXT NOT NULL,
  segment_id TEXT,
  feedback_type TEXT,
  payload_json TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS editor_versions (
  version TEXT PRIMARY KEY,
  status TEXT NOT NULL,
  metrics_json TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scene_performance (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset_id TEXT NOT NULL,
  segment_id TEXT,
  youtube_video_id TEXT,
  retention_30s REAL,
  relative_retention REAL,
  retention_drop REAL,
  retention_spike REAL,
  watch_duration REAL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS editor_runs (
  run_id TEXT PRIMARY KEY,
  asset_id TEXT NOT NULL,
  started_at TEXT,
  finished_at TEXT,
  ok INTEGER,
  report_json TEXT,
  error_code TEXT
);
"""


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


class EditorDB:
    def __init__(self, path: Path | None = None):
        self.path = Path(path or db_path())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            # additive columns for geo story (safe if already present)
            for col, typ in (
                ("geo_story_value", "REAL"),
                ("story_phase", "TEXT"),
                ("keep_for_continuity", "INTEGER"),
            ):
                try:
                    conn.execute(f"ALTER TABLE scene_dna ADD COLUMN {col} {typ}")
                except sqlite3.OperationalError:
                    pass
            conn.execute(
                "INSERT OR IGNORE INTO schema_migrations(id, applied_at) VALUES(?,?)",
                ("editor_v2_1", _utc()),
            )
            conn.execute(
                "INSERT OR IGNORE INTO schema_migrations(id, applied_at) VALUES(?,?)",
                ("editor_v2_2_geo_story", _utc()),
            )
            conn.commit()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.path), timeout=60)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        try:
            yield conn
        finally:
            conn.close()

    def replace_dna(self, asset_id: str, rows: list[dict[str, Any]]) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM scene_dna WHERE asset_id=?", (asset_id,))
            for r in rows:
                conn.execute(
                    """
                    INSERT INTO scene_dna(
                      asset_id, segment_id, start_time, end_time, duration,
                      visual_quality, sharpness, blur, shake, exposure, darkness,
                      motion_score, vehicle_motion, stationary_probability,
                      scene_type, weather, day_night, geo_confidence, location,
                      borough, road_name, route, direction, ocr_evidence, landmarks,
                      duplicate_similarity, continuity_score, interest_score,
                      technical_score, edit_score, geo_story_value, story_phase,
                      keep_for_continuity, decision, reasons_json,
                      features_json, model_version, created_at
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        asset_id,
                        r["segment_id"],
                        r["start_time"],
                        r["end_time"],
                        r["duration"],
                        r.get("visual_quality"),
                        r.get("sharpness"),
                        r.get("blur"),
                        r.get("shake"),
                        r.get("exposure"),
                        r.get("darkness"),
                        r.get("motion_score"),
                        r.get("vehicle_motion"),
                        r.get("stationary_probability"),
                        r.get("scene_type"),
                        r.get("weather"),
                        r.get("day_night"),
                        r.get("geo_confidence"),
                        r.get("location"),
                        r.get("borough"),
                        r.get("road_name"),
                        r.get("route"),
                        r.get("direction"),
                        r.get("ocr_evidence"),
                        r.get("landmarks"),
                        r.get("duplicate_similarity"),
                        r.get("continuity_score"),
                        r.get("interest_score"),
                        r.get("technical_score"),
                        r.get("edit_score"),
                        r.get("geo_story_value"),
                        r.get("story_phase"),
                        1 if r.get("keep_for_continuity") else 0,
                        r.get("decision"),
                        json.dumps(r.get("reasons") or []),
                        json.dumps(r.get("features") or {}),
                        r.get("model_version"),
                        _utc(),
                    ),
                )
            conn.commit()

    def list_dna(self, asset_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM scene_dna WHERE asset_id=? ORDER BY start_time",
                (asset_id,),
            ).fetchall()
            return [dict(r) for r in rows]

    def record_run(self, row: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO editor_runs(run_id, asset_id, started_at, finished_at, ok, report_json, error_code)
                VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(run_id) DO UPDATE SET
                  finished_at=excluded.finished_at, ok=excluded.ok,
                  report_json=excluded.report_json, error_code=excluded.error_code
                """,
                (
                    row["run_id"],
                    row["asset_id"],
                    row.get("started_at"),
                    row.get("finished_at"),
                    1 if row.get("ok") else 0,
                    json.dumps(row.get("report") or {}),
                    row.get("error_code"),
                ),
            )
            conn.commit()

    def record_ai_decision(self, asset_id: str, segment_id: str, decision: str, model_version: str, features: dict) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO editor_decisions(asset_id, segment_id, model_version, ai_decision, human_decision, features_json, created_at)
                VALUES(?,?,?,?,NULL,?,?)
                """,
                (asset_id, segment_id, model_version, decision, json.dumps(features), _utc()),
            )
            conn.commit()
