"""SQLite media index."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from agents.common import db_path, ensure_dirs, get_logger, utc_now

SCHEMA = """
CREATE TABLE IF NOT EXISTS media (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file_path TEXT NOT NULL UNIQUE,
    duration REAL,
    width INTEGER,
    height INTEGER,
    fps REAL,
    video_codec TEXT,
    audio_codec TEXT,
    creation_time TEXT,
    orientation TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL,
    analyzed_at TEXT,
    output_path TEXT,
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_media_status ON media(status);
"""


def connect() -> sqlite3.Connection:
    ensure_dirs()
    conn = sqlite3.connect(str(db_path()))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    log = get_logger("video-agent.db")
    with connect() as conn:
        conn.executescript(SCHEMA)
        conn.commit()
    log.info("database ready: %s", db_path())


def upsert_media(row: dict[str, Any]) -> int:
    now = utc_now()
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO media (
                file_path, duration, width, height, fps,
                video_codec, audio_codec, creation_time, orientation,
                status, created_at, analyzed_at, output_path, error_message
            ) VALUES (
                :file_path, :duration, :width, :height, :fps,
                :video_codec, :audio_codec, :creation_time, :orientation,
                :status, :created_at, :analyzed_at, :output_path, :error_message
            )
            ON CONFLICT(file_path) DO UPDATE SET
                duration=excluded.duration,
                width=excluded.width,
                height=excluded.height,
                fps=excluded.fps,
                video_codec=excluded.video_codec,
                audio_codec=excluded.audio_codec,
                creation_time=excluded.creation_time,
                orientation=excluded.orientation,
                status=excluded.status,
                analyzed_at=excluded.analyzed_at,
                output_path=excluded.output_path,
                error_message=excluded.error_message
            """,
            {
                "file_path": row.get("file_path"),
                "duration": row.get("duration"),
                "width": row.get("width"),
                "height": row.get("height"),
                "fps": row.get("fps"),
                "video_codec": row.get("video_codec"),
                "audio_codec": row.get("audio_codec"),
                "creation_time": row.get("creation_time"),
                "orientation": row.get("orientation"),
                "status": row.get("status") or "pending",
                "created_at": row.get("created_at") or now,
                "analyzed_at": row.get("analyzed_at"),
                "output_path": row.get("output_path"),
                "error_message": row.get("error_message"),
            },
        )
        conn.commit()
        return int(cur.lastrowid or 0)


def update_media(file_path: str, **fields: Any) -> None:
    if not fields:
        return
    cols = ", ".join(f"{k}=?" for k in fields)
    vals = list(fields.values()) + [file_path]
    with connect() as conn:
        conn.execute(f"UPDATE media SET {cols} WHERE file_path=?", vals)
        conn.commit()


def list_media(*, status: str | None = None) -> list[dict[str, Any]]:
    with connect() as conn:
        if status:
            rows = conn.execute("SELECT * FROM media WHERE status=? ORDER BY id", (status,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM media ORDER BY id").fetchall()
    return [dict(r) for r in rows]


def get_media(file_path: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM media WHERE file_path=?", (file_path,)).fetchone()
    return dict(row) if row else None
