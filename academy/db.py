"""SQLite storage for Academy. The database lives under academy/var or ACADEMY_DB."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from academy.standards import REQUIRED_SOURCE_FIELDS, SOURCES

ROOT = Path(__file__).resolve().parent
DEFAULT_DB = ROOT / "var" / "academy.sqlite"


def db_path() -> Path:
    raw = os.environ.get("ACADEMY_DB", "").strip()
    return Path(raw) if raw else DEFAULT_DB


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                display_name TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS profiles (
                user_id TEXT PRIMARY KEY REFERENCES users(id),
                days_per_week INTEGER NOT NULL,
                minutes_per_day INTEGER NOT NULL,
                target_track TEXT NOT NULL,
                target_date TEXT NOT NULL,
                esl_level TEXT,
                math_band TEXT,
                plan_saved INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS placement_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                score INTEGER NOT NULL,
                result TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS plan_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                lesson_id TEXT NOT NULL,
                scheduled_on TEXT NOT NULL,
                status TEXT NOT NULL,
                fit TEXT NOT NULL,
                UNIQUE(user_id, lesson_id)
            );
            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                lesson_id TEXT NOT NULL,
                item_id TEXT NOT NULL,
                topic TEXT NOT NULL,
                correct INTEGER NOT NULL,
                answer TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS mistakes (
                user_id TEXT NOT NULL,
                lesson_id TEXT NOT NULL,
                item_id TEXT NOT NULL,
                status TEXT NOT NULL,
                times_wrong INTEGER NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, lesson_id, item_id)
            );
            CREATE TABLE IF NOT EXISTS daily_logs (
                user_id TEXT NOT NULL,
                day TEXT NOT NULL,
                minutes INTEGER NOT NULL,
                correct INTEGER NOT NULL,
                incorrect INTEGER NOT NULL,
                PRIMARY KEY (user_id, day)
            );
            CREATE TABLE IF NOT EXISTS practice_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                lesson_id TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS vocab_status (
                user_id TEXT NOT NULL,
                lesson_id TEXT NOT NULL,
                term TEXT NOT NULL,
                status TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (user_id, lesson_id, term)
            );
            CREATE TABLE IF NOT EXISTS tutor_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                mode TEXT NOT NULL,
                reason TEXT NOT NULL,
                char_count INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sources (
                source_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                publisher TEXT NOT NULL,
                date_type TEXT NOT NULL,
                date_value TEXT NOT NULL,
                scope TEXT NOT NULL,
                maps_to TEXT NOT NULL,
                constraint_note TEXT NOT NULL
            );
            """
        )
        for source in SOURCES:
            missing = [field for field in REQUIRED_SOURCE_FIELDS if not source.get(field)]
            if missing:
                raise RuntimeError(f"source {source.get('source_id')} missing {missing}")
            conn.execute(
                """
                INSERT INTO sources (
                    source_id, title, url, publisher, date_type, date_value,
                    scope, maps_to, constraint_note
                ) VALUES (
                    :source_id, :title, :url, :publisher, :date_type, :date_value,
                    :scope, :maps_to, :constraint_note
                )
                ON CONFLICT(source_id) DO UPDATE SET
                    title=excluded.title,
                    url=excluded.url,
                    publisher=excluded.publisher,
                    date_type=excluded.date_type,
                    date_value=excluded.date_value,
                    scope=excluded.scope,
                    maps_to=excluded.maps_to,
                    constraint_note=excluded.constraint_note
                """,
                source,
            )
        conn.commit()
