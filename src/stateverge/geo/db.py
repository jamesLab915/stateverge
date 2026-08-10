"""SQLite geo_index — authoritative geo state (derived only)."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS assets (
  asset_id TEXT PRIMARY KEY,
  source_path TEXT NOT NULL UNIQUE,
  file_name TEXT,
  file_size INTEGER,
  mtime REAL,
  duration REAL,
  width INTEGER,
  height INTEGER,
  fps REAL,
  codec TEXT,
  creation_time TEXT,
  sha256_fast TEXT,
  scan_status TEXT,
  geo_status TEXT,
  last_scanned_at TEXT,
  pipeline_version TEXT,
  confidence REAL,
  sidecar_path TEXT,
  meta_json TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_geo_assets_status ON assets(geo_status);
CREATE INDEX IF NOT EXISTS idx_geo_assets_scan ON assets(scan_status);

CREATE TABLE IF NOT EXISTS gps_points (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset_id TEXT NOT NULL,
  timestamp_sec REAL,
  latitude REAL,
  longitude REAL,
  altitude REAL,
  speed REAL,
  heading REAL,
  source TEXT,
  confidence REAL,
  FOREIGN KEY(asset_id) REFERENCES assets(asset_id)
);
CREATE INDEX IF NOT EXISTS idx_gps_asset ON gps_points(asset_id);

CREATE TABLE IF NOT EXISTS visual_detections (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset_id TEXT NOT NULL,
  timestamp_sec REAL,
  detection_type TEXT,
  raw_text TEXT,
  normalized_text TEXT,
  confidence REAL,
  frame_path TEXT,
  model TEXT,
  metadata_json TEXT,
  FOREIGN KEY(asset_id) REFERENCES assets(asset_id)
);
CREATE INDEX IF NOT EXISTS idx_det_asset ON visual_detections(asset_id);

CREATE TABLE IF NOT EXISTS route_segments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset_id TEXT NOT NULL,
  start_sec REAL,
  end_sec REAL,
  country TEXT,
  state TEXT,
  city TEXT,
  borough TEXT,
  neighborhood TEXT,
  road TEXT,
  route_number TEXT,
  intersection TEXT,
  direction TEXT,
  bridge TEXT,
  tunnel TEXT,
  latitude_start REAL,
  longitude_start REAL,
  latitude_end REAL,
  longitude_end REAL,
  confidence REAL,
  evidence_json TEXT,
  FOREIGN KEY(asset_id) REFERENCES assets(asset_id)
);
CREATE INDEX IF NOT EXISTS idx_route_asset ON route_segments(asset_id);
CREATE INDEX IF NOT EXISTS idx_route_borough ON route_segments(borough);
CREATE INDEX IF NOT EXISTS idx_route_road ON route_segments(road);

CREATE TABLE IF NOT EXISTS asset_tags (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset_id TEXT NOT NULL,
  tag TEXT NOT NULL,
  tag_type TEXT,
  confidence REAL,
  source TEXT,
  UNIQUE(asset_id, tag, tag_type)
);
CREATE INDEX IF NOT EXISTS idx_tags_tag ON asset_tags(tag);

CREATE TABLE IF NOT EXISTS geo_evidence (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  asset_id TEXT NOT NULL,
  timestamp_sec REAL,
  evidence_type TEXT,
  value TEXT,
  confidence REAL,
  source TEXT,
  details_json TEXT
);

CREATE TABLE IF NOT EXISTS scan_runs (
  run_id TEXT PRIMARY KEY,
  started_at TEXT,
  finished_at TEXT,
  asset_count INTEGER,
  processed INTEGER,
  skipped INTEGER,
  failed INTEGER,
  unknown INTEGER,
  version TEXT
);

CREATE TABLE IF NOT EXISTS map_regions (
  region TEXT PRIMARY KEY,
  url TEXT,
  local_path TEXT,
  size_bytes INTEGER,
  sha256 TEXT,
  downloaded_at TEXT,
  osm_timestamp TEXT,
  verified INTEGER
);
"""


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


class GeoDB:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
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

    def get_asset(self, asset_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM assets WHERE asset_id=?", (asset_id,)).fetchone()
            return dict(row) if row else None

    def get_by_path(self, path: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM assets WHERE source_path=?", (path,)).fetchone()
            return dict(row) if row else None

    def upsert_asset(self, row: dict[str, Any]) -> None:
        now = _utc()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO assets(
                  asset_id, source_path, file_name, file_size, mtime, duration, width, height,
                  fps, codec, creation_time, sha256_fast, scan_status, geo_status,
                  last_scanned_at, pipeline_version, confidence, sidecar_path, meta_json,
                  created_at, updated_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(asset_id) DO UPDATE SET
                  source_path=excluded.source_path,
                  file_name=excluded.file_name,
                  file_size=excluded.file_size,
                  mtime=excluded.mtime,
                  duration=excluded.duration,
                  width=excluded.width,
                  height=excluded.height,
                  fps=excluded.fps,
                  codec=excluded.codec,
                  creation_time=excluded.creation_time,
                  sha256_fast=excluded.sha256_fast,
                  scan_status=excluded.scan_status,
                  geo_status=excluded.geo_status,
                  last_scanned_at=excluded.last_scanned_at,
                  pipeline_version=excluded.pipeline_version,
                  confidence=excluded.confidence,
                  sidecar_path=excluded.sidecar_path,
                  meta_json=excluded.meta_json,
                  updated_at=excluded.updated_at
                """,
                (
                    row["asset_id"],
                    row["source_path"],
                    row.get("file_name"),
                    row.get("file_size"),
                    row.get("mtime"),
                    row.get("duration"),
                    row.get("width"),
                    row.get("height"),
                    row.get("fps"),
                    row.get("codec"),
                    row.get("creation_time"),
                    row.get("sha256_fast"),
                    row.get("scan_status"),
                    row.get("geo_status"),
                    row.get("last_scanned_at"),
                    row.get("pipeline_version"),
                    row.get("confidence"),
                    row.get("sidecar_path"),
                    json.dumps(row.get("meta") or {}),
                    row.get("created_at") or now,
                    now,
                ),
            )
            conn.commit()

    def clear_asset_derived(self, asset_id: str) -> None:
        with self.connect() as conn:
            for table in ("gps_points", "visual_detections", "route_segments", "asset_tags", "geo_evidence"):
                conn.execute(f"DELETE FROM {table} WHERE asset_id=?", (asset_id,))
            conn.commit()

    def insert_gps(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO gps_points(
                  asset_id, timestamp_sec, latitude, longitude, altitude, speed, heading, source, confidence
                ) VALUES(?,?,?,?,?,?,?,?,?)
                """,
                [
                    (
                        r["asset_id"],
                        r.get("timestamp_sec"),
                        r.get("latitude"),
                        r.get("longitude"),
                        r.get("altitude"),
                        r.get("speed"),
                        r.get("heading"),
                        r.get("source"),
                        r.get("confidence"),
                    )
                    for r in rows
                ],
            )
            conn.commit()

    def insert_detections(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO visual_detections(
                  asset_id, timestamp_sec, detection_type, raw_text, normalized_text,
                  confidence, frame_path, model, metadata_json
                ) VALUES(?,?,?,?,?,?,?,?,?)
                """,
                [
                    (
                        r["asset_id"],
                        r.get("timestamp_sec"),
                        r.get("detection_type"),
                        r.get("raw_text"),
                        r.get("normalized_text"),
                        r.get("confidence"),
                        r.get("frame_path"),
                        r.get("model"),
                        json.dumps(r.get("metadata") or {}),
                    )
                    for r in rows
                ],
            )
            conn.commit()

    def insert_segments(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO route_segments(
                  asset_id, start_sec, end_sec, country, state, city, borough, neighborhood,
                  road, route_number, intersection, direction, bridge, tunnel,
                  latitude_start, longitude_start, latitude_end, longitude_end,
                  confidence, evidence_json
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                [
                    (
                        r["asset_id"],
                        r.get("start_sec"),
                        r.get("end_sec"),
                        r.get("country"),
                        r.get("state"),
                        r.get("city"),
                        r.get("borough"),
                        r.get("neighborhood"),
                        r.get("road"),
                        r.get("route_number"),
                        r.get("intersection"),
                        r.get("direction"),
                        r.get("bridge"),
                        r.get("tunnel"),
                        r.get("latitude_start"),
                        r.get("longitude_start"),
                        r.get("latitude_end"),
                        r.get("longitude_end"),
                        r.get("confidence"),
                        json.dumps(r.get("evidence") or {}),
                    )
                    for r in rows
                ],
            )
            conn.commit()

    def insert_tags(self, asset_id: str, tags: list[dict[str, Any]]) -> None:
        if not tags:
            return
        with self.connect() as conn:
            for t in tags:
                conn.execute(
                    """
                    INSERT INTO asset_tags(asset_id, tag, tag_type, confidence, source)
                    VALUES(?,?,?,?,?)
                    ON CONFLICT(asset_id, tag, tag_type) DO UPDATE SET
                      confidence=excluded.confidence, source=excluded.source
                    """,
                    (asset_id, t["tag"], t.get("tag_type"), t.get("confidence"), t.get("source")),
                )
            conn.commit()

    def insert_evidence(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        with self.connect() as conn:
            conn.executemany(
                """
                INSERT INTO geo_evidence(asset_id, timestamp_sec, evidence_type, value, confidence, source, details_json)
                VALUES(?,?,?,?,?,?,?)
                """,
                [
                    (
                        r["asset_id"],
                        r.get("timestamp_sec"),
                        r.get("evidence_type"),
                        r.get("value"),
                        r.get("confidence"),
                        r.get("source"),
                        json.dumps(r.get("details") or {}),
                    )
                    for r in rows
                ],
            )
            conn.commit()

    def record_run(self, row: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO scan_runs(run_id, started_at, finished_at, asset_count, processed, skipped, failed, unknown, version)
                VALUES(?,?,?,?,?,?,?,?,?)
                ON CONFLICT(run_id) DO UPDATE SET
                  finished_at=excluded.finished_at,
                  processed=excluded.processed,
                  skipped=excluded.skipped,
                  failed=excluded.failed,
                  unknown=excluded.unknown
                """,
                (
                    row["run_id"],
                    row.get("started_at"),
                    row.get("finished_at"),
                    row.get("asset_count"),
                    row.get("processed"),
                    row.get("skipped"),
                    row.get("failed"),
                    row.get("unknown"),
                    row.get("version"),
                ),
            )
            conn.commit()

    def counts(self) -> dict[str, Any]:
        with self.connect() as conn:
            total = conn.execute("SELECT COUNT(*) AS n FROM assets").fetchone()["n"]
            by = {
                str(r["geo_status"] or "NULL"): int(r["n"])
                for r in conn.execute(
                    "SELECT geo_status, COUNT(*) AS n FROM assets GROUP BY geo_status"
                ).fetchall()
            }
            return {"total": int(total), "by_geo_status": by}

    def search(
        self,
        *,
        borough: str | None = None,
        road: str | None = None,
        bridge: str | None = None,
        tunnel: str | None = None,
        landmark: str | None = None,
        tag: str | None = None,
        min_confidence: float = 0.0,
        min_duration: float = 0.0,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        sql = "SELECT DISTINCT a.* FROM assets a"
        joins = []
        wh = ["COALESCE(a.confidence,0) >= ?", "COALESCE(a.duration,0) >= ?"]
        args: list[Any] = [min_confidence, min_duration]
        if borough or road or bridge or tunnel:
            joins.append("JOIN route_segments r ON r.asset_id=a.asset_id")
            if borough:
                wh.append("r.borough LIKE ?")
                args.append(f"%{borough}%")
            if road:
                wh.append("(r.road LIKE ? OR r.route_number LIKE ?)")
                args.extend([f"%{road}%", f"%{road}%"])
            if bridge:
                wh.append("r.bridge LIKE ?")
                args.append(f"%{bridge}%")
            if tunnel:
                wh.append("r.tunnel LIKE ?")
                args.append(f"%{tunnel}%")
        if landmark or tag:
            joins.append("JOIN asset_tags t ON t.asset_id=a.asset_id")
            if landmark:
                wh.append("(t.tag LIKE ? AND t.tag_type='landmark')")
                args.append(f"%{landmark}%")
            if tag:
                wh.append("t.tag LIKE ?")
                args.append(f"%{tag}%")
        q = f"{sql} {' '.join(joins)} WHERE {' AND '.join(wh)} ORDER BY a.confidence DESC LIMIT ?"
        args.append(limit)
        with self.connect() as conn:
            return [dict(r) for r in conn.execute(q, args).fetchall()]

    def top_tags(self, tag_type: str, *, limit: int = 10) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT tag, COUNT(*) AS n, AVG(confidence) AS avg_c
                FROM asset_tags WHERE tag_type=?
                GROUP BY tag ORDER BY n DESC LIMIT ?
                """,
                (tag_type, limit),
            ).fetchall()
            return [dict(r) for r in rows]
