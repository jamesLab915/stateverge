"""Production registry — track rendered outputs and prevent duplicate work."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from agents.common import ensure_dirs, get_config, get_logger, log_error, resolve_path, utc_now
from agents.source_hash import compute_source_hash

REGISTRY_DB = "production_registry.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS render_registry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_path TEXT NOT NULL,
    source_hash TEXT NOT NULL,
    output_path TEXT,
    output_type TEXT NOT NULL,
    rendered_at TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_registry_hash_type ON render_registry(source_hash, output_type);
CREATE INDEX IF NOT EXISTS idx_registry_status ON render_registry(status);
"""


def registry_db_path() -> Path:
    cfg = get_config()
    name = (cfg.get("registry") or {}).get("filename") or REGISTRY_DB
    db_dir = resolve_path("db_dir")
    db_dir.mkdir(parents=True, exist_ok=True)
    return db_dir / name


def connect() -> sqlite3.Connection:
    ensure_dirs()
    conn = sqlite3.connect(str(registry_db_path()))
    conn.row_factory = sqlite3.Row
    return conn


def init_registry() -> None:
    log = get_logger("video-agent.registry")
    with connect() as conn:
        conn.executescript(SCHEMA)
        conn.commit()
    log.info("registry ready: %s", registry_db_path())


def register_render(
    *,
    source_path: str | Path,
    source_hash: str,
    output_type: str,
    status: str,
    output_path: str | Path | None = None,
    error_message: str | None = None,
) -> int:
    with connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO render_registry (
                source_path, source_hash, output_path, output_type,
                rendered_at, status, error_message
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(source_path),
                source_hash,
                str(output_path) if output_path else None,
                output_type,
                utc_now() if status in ("success", "failed") else None,
                status,
                error_message,
            ),
        )
        conn.commit()
        return int(cur.lastrowid or 0)


def get_latest_success(source_hash: str, output_type: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute(
            """
            SELECT * FROM render_registry
            WHERE source_hash=? AND output_type=? AND status='success'
            ORDER BY id DESC LIMIT 1
            """,
            (source_hash, output_type),
        ).fetchone()
    return dict(row) if row else None


def should_skip(
    source_path: Path,
    output_type: str,
    *,
    force: bool = False,
) -> bool:
    """Return True if a successful render exists and output file is present."""
    if force:
        return False
    try:
        sh = compute_source_hash(source_path)
        row = get_latest_success(sh, output_type)
        if not row:
            return False
        out = row.get("output_path")
        return bool(out and Path(out).exists() and Path(out).stat().st_size > 0)
    except OSError:
        return False


def list_registry(*, limit: int = 100) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT * FROM render_registry ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def format_registry_report(limit: int = 50) -> str:
    rows = list_registry(limit=limit)
    if not rows:
        return "Registry empty."
    lines = [
        f"{'ID':>4}  {'TYPE':<12}  {'STATUS':<8}  {'OUTPUT':<40}  SOURCE",
        "-" * 100,
    ]
    for r in rows:
        out = (r.get("output_path") or "-")[-40:]
        src = Path(r.get("source_path") or "").name
        lines.append(
            f"{r['id']:>4}  {r.get('output_type','?'):<12}  {r.get('status','?'):<8}  {out:<40}  {src}"
        )
    return "\n".join(lines)


def record_success(
    source_path: Path,
    output_path: Path,
    output_type: str,
    *,
    source_hash: str | None = None,
) -> None:
    sh = source_hash or compute_source_hash(source_path)
    register_render(
        source_path=source_path,
        source_hash=sh,
        output_type=output_type,
        status="success",
        output_path=output_path,
    )


def record_failure(
    source_path: Path,
    output_type: str,
    error_message: str,
    *,
    source_hash: str | None = None,
) -> None:
    try:
        sh = source_hash or compute_source_hash(source_path)
    except OSError as exc:
        log_error(f"registry.record_failure({source_path})", exc)
        sh = "unknown"
    register_render(
        source_path=source_path,
        source_hash=sh,
        output_type=output_type,
        status="failed",
        error_message=error_message,
    )
