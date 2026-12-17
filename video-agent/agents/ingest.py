"""Scan input directory and register videos in SQLite."""

from __future__ import annotations

from pathlib import Path

from agents import db
from agents.common import ensure_dirs, get_config, get_logger, log_error, resolve_path, utc_now


def video_extensions() -> set[str]:
    cfg = get_config()
    exts = cfg.get("extensions", {}).get("video") or [".mp4", ".mov", ".m4v", ".mkv"]
    return {e.lower() if e.startswith(".") else f".{e.lower()}" for e in exts}


def scan_input_dir() -> list[Path]:
    """Return sorted list of video files under input/."""
    ensure_dirs()
    input_dir = resolve_path("input_dir")
    exts = video_extensions()
    files: list[Path] = []
    if not input_dir.exists():
        return files
    for p in sorted(input_dir.rglob("*")):
        if p.is_file() and p.suffix.lower() in exts:
            files.append(p.resolve())
    return files


def register_file(path: Path) -> dict | None:
    log = get_logger("video-agent.ingest")
    try:
        existing = db.get_media(str(path))
        if existing:
            log.debug("already indexed: %s", path)
            return existing
        row = {
            "file_path": str(path),
            "status": "pending",
            "created_at": utc_now(),
        }
        db.upsert_media(row)
        log.info("registered: %s", path.name)
        return db.get_media(str(path))
    except Exception as exc:
        log_error(f"ingest.register_file({path})", exc)
        return None


def scan_and_register() -> list[dict]:
    """Scan input/ and upsert all videos into media_index.db."""
    log = get_logger("video-agent.ingest")
    db.init_db()
    files = scan_input_dir()
    log.info("found %d video(s) in input/", len(files))
    results: list[dict] = []
    for path in files:
        row = register_file(path)
        if row:
            results.append(row)
    return results
