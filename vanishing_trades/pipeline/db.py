"""SQLite 追踪层。

记录每一集（trade + lang）的整体进度，以及每个步骤的完成状态、
产物路径和报错信息，便于断点续跑与 `--list` 查询。
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from config import settings

# 步骤名称约定（与 main.py 的流水线顺序一致）
STEPS = (
    "fetch",
    "upscale",
    "script",
    "tts",
    "compose",
    "visual_polish",
    "quality_gate",
    "metadata",
    "review",
    "upload",
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS episodes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    trade       TEXT NOT NULL,
    lang        TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'pending',
    title       TEXT,
    output_path TEXT,
    youtube_id  TEXT,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    UNIQUE(trade, lang)
);

CREATE TABLE IF NOT EXISTS steps (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    episode_id  INTEGER NOT NULL,
    name        TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'pending',
    artifact    TEXT,
    error       TEXT,
    updated_at  TEXT NOT NULL,
    UNIQUE(episode_id, name),
    FOREIGN KEY(episode_id) REFERENCES episodes(id) ON DELETE CASCADE
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: str | None = None) -> None:
        self.path = str(path or settings.db_path)
        settings.ensure_dirs()
        with self._conn() as conn:
            conn.executescript(_SCHEMA)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # ---- episodes -------------------------------------------------------
    def get_or_create_episode(self, trade: str, lang: str) -> int:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT id FROM episodes WHERE trade=? AND lang=?", (trade, lang)
            ).fetchone()
            if row:
                ep_id = int(row["id"])
                self._ensure_step_rows(conn, ep_id)
                return ep_id
            now = _now()
            cur = conn.execute(
                "INSERT INTO episodes(trade, lang, status, created_at, updated_at) "
                "VALUES(?,?,?,?,?)",
                (trade, lang, "pending", now, now),
            )
            ep_id = int(cur.lastrowid)
            self._ensure_step_rows(conn, ep_id, now)
            return ep_id

    def _ensure_step_rows(self, conn: sqlite3.Connection, episode_id: int, now: str | None = None) -> None:
        ts = now or _now()
        for name in STEPS:
            conn.execute(
                "INSERT OR IGNORE INTO steps(episode_id, name, status, updated_at) "
                "VALUES(?,?,?,?)",
                (episode_id, name, "pending", ts),
            )

    def update_episode(self, episode_id: int, **fields: Any) -> None:
        if not fields:
            return
        fields["updated_at"] = _now()
        cols = ", ".join(f"{k}=?" for k in fields)
        with self._conn() as conn:
            conn.execute(
                f"UPDATE episodes SET {cols} WHERE id=?",
                (*fields.values(), episode_id),
            )

    def list_episodes(self) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT * FROM episodes ORDER BY created_at"
            ).fetchall()
            episodes = [dict(r) for r in rows]
            for ep in episodes:
                self._ensure_step_rows(conn, ep["id"])
                step_rows = conn.execute(
                    "SELECT name, status FROM steps WHERE episode_id=?",
                    (ep["id"],),
                ).fetchall()
                ep["steps"] = {r["name"]: r["status"] for r in step_rows}
            return episodes

    # ---- steps ----------------------------------------------------------
    def step_status(self, episode_id: int, name: str) -> str:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT status FROM steps WHERE episode_id=? AND name=?",
                (episode_id, name),
            ).fetchone()
            return row["status"] if row else "pending"

    def is_done(self, episode_id: int, name: str) -> bool:
        return self.step_status(episode_id, name) == "done"

    def set_step(
        self,
        episode_id: int,
        name: str,
        status: str,
        artifact: str | None = None,
        error: str | None = None,
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO steps(episode_id, name, status, artifact, error, updated_at) "
                "VALUES(?,?,?,?,?,?) "
                "ON CONFLICT(episode_id, name) DO UPDATE SET "
                "status=excluded.status, "
                "artifact=COALESCE(excluded.artifact, steps.artifact), "
                "error=excluded.error, updated_at=excluded.updated_at",
                (episode_id, name, status, artifact, error, _now()),
            )

    def get_artifact(self, episode_id: int, name: str) -> str | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT artifact FROM steps WHERE episode_id=? AND name=?",
                (episode_id, name),
            ).fetchone()
            return row["artifact"] if row and row["artifact"] else None


def format_episode_table(episodes: list[dict[str, Any]]) -> str:
    """把 list_episodes() 的结果渲染成可读表格（供 --list 使用）。"""
    if not episodes:
        return "（还没有任何集数。用 `python main.py --trade <name> --lang zh` 开始制作。）"

    lines = []
    header = f"{'TRADE':<22} {'LANG':<6} {'STATUS':<10} PROGRESS"
    lines.append(header)
    lines.append("-" * len(header))
    for ep in episodes:
        steps = ep.get("steps", {})
        progress = " ".join(
            f"{name}:{_mark(steps.get(name, 'pending'))}" for name in STEPS
        )
        lines.append(
            f"{ep['trade']:<22} {ep['lang']:<6} {ep['status']:<10} {progress}"
        )
        if ep.get("youtube_id"):
            lines.append(f"  └─ https://youtu.be/{ep['youtube_id']}")
    return "\n".join(lines)


def _mark(status: str) -> str:
    return {
        "done": "✓",
        "running": "…",
        "error": "✗",
        "failed": "✗",
        "warning": "⚠",
        "skipped": "−",
        "approved": "A",
        "uploaded": "↑",
        "published": "↑",
        "pending_review": "⏸",
        "pending": "·",
    }.get(status, "·")
