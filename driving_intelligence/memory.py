"""driving_memory.sqlite — incremental, resume, dedup. Never writes sources."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from driving_intelligence.config import db_path, load_config

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
  video_id TEXT PRIMARY KEY,
  source_path TEXT NOT NULL UNIQUE,
  file_name TEXT,
  file_size INTEGER,
  mtime REAL,
  duration REAL,
  width INTEGER,
  height INTEGER,
  fps REAL,
  codec TEXT,
  gps_status TEXT,
  analyze_status TEXT,
  analyze_hash TEXT,
  last_scanned_at TEXT,
  last_analyzed_at TEXT,
  probe_json TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_videos_status ON videos(analyze_status);
CREATE INDEX IF NOT EXISTS idx_videos_duration ON videos(duration);

CREATE TABLE IF NOT EXISTS scenes (
  scene_id TEXT PRIMARY KEY,
  video_id TEXT NOT NULL,
  start_time REAL,
  end_time REAL,
  duration REAL,
  json TEXT NOT NULL,
  quality REAL,
  interestingness REAL,
  gps_status TEXT,
  embedding_id TEXT,
  FOREIGN KEY(video_id) REFERENCES videos(video_id)
);
CREATE INDEX IF NOT EXISTS idx_scenes_video ON scenes(video_id);

CREATE TABLE IF NOT EXISTS routes (
  route_id TEXT PRIMARY KEY,
  video_id TEXT,
  json TEXT NOT NULL,
  gps_status TEXT,
  confidence REAL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS route_segments (
  segment_id TEXT PRIMARY KEY,
  route_id TEXT NOT NULL,
  start_time REAL,
  end_time REAL,
  from_location TEXT,
  to_location TEXT,
  road_name TEXT,
  json TEXT NOT NULL,
  FOREIGN KEY(route_id) REFERENCES routes(route_id)
);
CREATE INDEX IF NOT EXISTS idx_rseg_route ON route_segments(route_id);

CREATE TABLE IF NOT EXISTS pois (
  poi_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scene_pois (
  scene_id TEXT NOT NULL,
  poi_id TEXT NOT NULL,
  confidence REAL,
  evidence_json TEXT,
  PRIMARY KEY (scene_id, poi_id)
);

CREATE TABLE IF NOT EXISTS embeddings (
  embedding_id TEXT PRIMARY KEY,
  scene_id TEXT,
  backend TEXT,
  dim INTEGER,
  vector_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS opportunities (
  route_candidate_id TEXT PRIMARY KEY,
  recommendation TEXT,
  route_score REAL,
  json TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS production_runs (
  run_id TEXT PRIMARY KEY,
  lineage_id TEXT,
  status TEXT,
  started_at TEXT,
  finished_at TEXT,
  error TEXT,
  retry_count INTEGER DEFAULT 0,
  json TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS youtube_results (
  video_id TEXT PRIMARY KEY,
  json TEXT NOT NULL,
  data_kind TEXT,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS step_status (
  run_id TEXT NOT NULL,
  step TEXT NOT NULL,
  status TEXT,
  started_at TEXT,
  finished_at TEXT,
  error TEXT,
  retry_count INTEGER DEFAULT 0,
  json TEXT,
  PRIMARY KEY (run_id, step)
);
"""


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


class DrivingMemory:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or db_path(load_config())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.path))
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def get_video(self, video_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            r = conn.execute("SELECT * FROM videos WHERE video_id=?", (video_id,)).fetchone()
            return dict(r) if r else None

    def get_by_path(self, source_path: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            r = conn.execute("SELECT * FROM videos WHERE source_path=?", (source_path,)).fetchone()
            return dict(r) if r else None

    def should_skip_analyze(self, video_id: str, file_size: int, mtime: float, analyze_hash: str) -> bool:
        row = self.get_video(video_id)
        if not row:
            return False
        if str(row.get("analyze_status") or "") != "DONE":
            return False
        if int(row.get("file_size") or 0) != int(file_size):
            return False
        if abs(float(row.get("mtime") or 0) - float(mtime)) > 0.5:
            return False
        if str(row.get("analyze_hash") or "") != analyze_hash:
            return False
        return True

    def upsert_video(self, rec: dict[str, Any]) -> None:
        now = _utc()
        rec = dict(rec)
        rec.setdefault("created_at", now)
        rec["updated_at"] = now
        cols = [
            "video_id", "source_path", "file_name", "file_size", "mtime", "duration",
            "width", "height", "fps", "codec", "gps_status", "analyze_status",
            "analyze_hash", "last_scanned_at", "last_analyzed_at", "probe_json",
            "created_at", "updated_at",
        ]
        vals = []
        for c in cols:
            v = rec.get(c)
            if c == "probe_json" and isinstance(v, dict):
                v = json.dumps(v, ensure_ascii=False)
            vals.append(v)
        placeholders = ",".join("?" * len(cols))
        updates = ",".join(f"{c}=excluded.{c}" for c in cols if c not in ("video_id", "created_at"))
        with self.connect() as conn:
            conn.execute(
                f"INSERT INTO videos ({','.join(cols)}) VALUES ({placeholders}) "
                f"ON CONFLICT(video_id) DO UPDATE SET {updates}",
                vals,
            )

    def replace_scenes(self, video_id: str, scenes: list[dict[str, Any]]) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM scenes WHERE video_id=?", (video_id,))
            for s in scenes:
                conn.execute(
                    "INSERT INTO scenes(scene_id,video_id,start_time,end_time,duration,json,quality,"
                    "interestingness,gps_status,embedding_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (
                        s["scene_id"], video_id, s.get("start_time"), s.get("end_time"), s.get("duration"),
                        json.dumps(s, ensure_ascii=False),
                        s.get("visual_quality"), s.get("interestingness_score"),
                        s.get("gps_status"), s.get("embedding_id"),
                    ),
                )

    def scenes_for(self, video_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT json FROM scenes WHERE video_id=? ORDER BY start_time", (video_id,)
            ).fetchall()
        out = []
        for r in rows:
            try:
                out.append(json.loads(r["json"]))
            except Exception:
                pass
        return out

    def all_scenes(self, limit: int = 5000) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT json FROM scenes LIMIT ?", (limit,)).fetchall()
        out = []
        for r in rows:
            try:
                out.append(json.loads(r["json"]))
            except Exception:
                pass
        return out

    def upsert_route(self, rec: dict[str, Any]) -> None:
        now = _utc()
        with self.connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO routes(route_id,video_id,json,gps_status,confidence,created_at) "
                "VALUES (?,?,?,?,?,?)",
                (
                    rec["route_id"], rec.get("video_id"), json.dumps(rec, ensure_ascii=False),
                    rec.get("gps_status"), rec.get("confidence"), now,
                ),
            )
            conn.execute("DELETE FROM route_segments WHERE route_id=?", (rec["route_id"],))
            for seg in rec.get("segments") or []:
                conn.execute(
                    "INSERT OR REPLACE INTO route_segments(segment_id,route_id,start_time,end_time,"
                    "from_location,to_location,road_name,json) VALUES (?,?,?,?,?,?,?,?)",
                    (
                        seg.get("segment_id"), rec["route_id"], seg.get("start_time"), seg.get("end_time"),
                        seg.get("from_location"), seg.get("to_location"), seg.get("road_name"),
                        json.dumps(seg, ensure_ascii=False),
                    ),
                )

    def routes(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT json FROM routes").fetchall()
        out = []
        for r in rows:
            try:
                out.append(json.loads(r["json"]))
            except Exception:
                pass
        return out

    def upsert_poi(self, rec: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO pois(poi_id,name,json) VALUES (?,?,?)",
                (rec["poi_id"], rec.get("name"), json.dumps(rec, ensure_ascii=False)),
            )

    def pois(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT json FROM pois").fetchall()
        out = []
        for r in rows:
            try:
                out.append(json.loads(r["json"]))
            except Exception:
                pass
        return out

    def link_scene_poi(self, scene_id: str, poi_id: str, confidence: float, evidence: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO scene_pois(scene_id,poi_id,confidence,evidence_json) VALUES (?,?,?,?)",
                (scene_id, poi_id, confidence, json.dumps(evidence, ensure_ascii=False)),
            )

    def upsert_embedding(self, rec: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO embeddings(embedding_id,scene_id,backend,dim,vector_json,created_at) "
                "VALUES (?,?,?,?,?,?)",
                (
                    rec["embedding_id"], rec.get("scene_id"), rec.get("backend"), rec.get("dim"),
                    json.dumps(rec.get("vector") or []), _utc(),
                ),
            )

    def upsert_opportunity(self, rec: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO opportunities(route_candidate_id,recommendation,route_score,json,created_at) "
                "VALUES (?,?,?,?,?)",
                (
                    rec["route_candidate_id"], rec.get("recommendation"), rec.get("route_score"),
                    json.dumps(rec, ensure_ascii=False), _utc(),
                ),
            )

    def opportunities(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT json FROM opportunities ORDER BY route_score DESC").fetchall()
        out = []
        for r in rows:
            try:
                out.append(json.loads(r["json"]))
            except Exception:
                pass
        return out

    def start_run(self, run_id: str, lineage_id: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO production_runs(run_id,lineage_id,status,started_at,finished_at,error,"
                "retry_count,json,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (run_id, lineage_id, "RUNNING", _utc(), None, None, 0, "{}", _utc()),
            )

    def finish_run(self, run_id: str, *, status: str, error: str | None, payload: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE production_runs SET status=?, finished_at=?, error=?, json=? WHERE run_id=?",
                (status, _utc(), error, json.dumps(payload, ensure_ascii=False), run_id),
            )

    def step_start(self, run_id: str, step: str) -> None:
        with self.connect() as conn:
            prev = conn.execute(
                "SELECT retry_count FROM step_status WHERE run_id=? AND step=?", (run_id, step)
            ).fetchone()
            retry = int(prev["retry_count"]) + 1 if prev else 0
            conn.execute(
                "INSERT OR REPLACE INTO step_status(run_id,step,status,started_at,finished_at,error,retry_count,json) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (run_id, step, "RUNNING", _utc(), None, None, retry, "{}"),
            )

    def step_finish(self, run_id: str, step: str, *, status: str, error: str | None = None, payload: dict | None = None) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE step_status SET status=?, finished_at=?, error=?, json=? WHERE run_id=? AND step=?",
                (status, _utc(), error, json.dumps(payload or {}, ensure_ascii=False), run_id, step),
            )

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        with self.connect() as conn:
            for table in ("videos", "scenes", "routes", "route_segments", "pois", "opportunities", "production_runs"):
                out[table] = int(conn.execute(f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"])
        return out
