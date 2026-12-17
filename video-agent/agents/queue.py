"""Batch render queue — pending / rendering / done / failed task JSON files."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from agents import analyze, db, ingest, quality_check, registry, render
from agents.common import (
    ensure_dirs,
    get_config,
    get_logger,
    log_error,
    project_root,
    utc_now,
    write_json,
)
from agents.source_hash import compute_source_hash

QUEUE_SUBDIRS = ("pending", "rendering", "done", "failed")


def queue_root() -> Path:
    cfg = get_config()
    rel = (cfg.get("queue") or {}).get("root") or "queue"
    p = Path(rel)
    return p if p.is_absolute() else project_root() / p


def queue_dir(name: str) -> Path:
    d = queue_root() / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def ensure_queue_dirs() -> None:
    for sub in QUEUE_SUBDIRS:
        queue_dir(sub)


def task_filename(source_hash: str, task_type: str) -> str:
    safe_hash = source_hash.replace(":", "_")[:48]
    return f"{safe_hash}_{task_type}.json"


def task_path_in(stage: str, source_hash: str, task_type: str) -> Path:
    return queue_dir(stage) / task_filename(source_hash, task_type)


def find_task_anywhere(source_hash: str, task_type: str) -> Path | None:
    for stage in QUEUE_SUBDIRS:
        p = task_path_in(stage, source_hash, task_type)
        if p.exists():
            return p
    return None


def load_task(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def save_task(path: Path, task: dict[str, Any]) -> None:
    write_json(path, task)


def move_task(src: Path, stage: str) -> Path:
    dst = queue_dir(stage) / src.name
    if dst.exists():
        dst.unlink()
    shutil.move(str(src), str(dst))
    return dst


def resolve_task_type(path: Path) -> str:
    row = db.get_media(str(path))
    orient = (row or {}).get("orientation")
    if not orient:
        meta = analyze.probe_video(path)
        if meta:
            orient = meta.get("orientation") or analyze.classify_orientation(
                int(meta.get("width") or 0), int(meta.get("height") or 0)
            )
    if orient == "portrait":
        return "shorts"
    return "long_music"


def default_title() -> str:
    return (get_config().get("title_burn") or {}).get("text") or "Untitled Video"


def build_task(path: Path, task_type: str) -> dict[str, Any]:
    sh = compute_source_hash(path)
    return {
        "source_path": str(path.resolve()),
        "source_hash": sh,
        "type": task_type,
        "title": default_title(),
        "created_at": utc_now(),
        "status": "pending",
    }


def enqueue_all(*, force: bool = False) -> int:
    """Scan input/ and create queue/pending/*.json tasks."""
    log = get_logger("video-agent.queue")
    ensure_queue_dirs()
    registry.init_registry()
    db.init_db()
    ingest.scan_and_register()

    count = 0
    for path in ingest.scan_input_dir():
        try:
            task_type = resolve_task_type(path)
            sh = compute_source_hash(path)

            if not force and registry.should_skip(path, task_type):
                log.info("registry skip enqueue: %s (%s)", path.name, task_type)
                continue

            existing = find_task_anywhere(sh, task_type)
            if existing and existing.parent.name in ("pending", "rendering"):
                log.debug("task already queued: %s", existing.name)
                continue
            if existing and existing.parent.name == "done" and not force:
                log.info("done task exists, skip: %s", path.name)
                continue

            task = build_task(path, task_type)
            out = task_path_in("pending", sh, task_type)
            save_task(out, task)
            log.info("enqueued: %s → %s (%s)", path.name, out.name, task_type)
            count += 1
        except Exception as exc:
            log_error(f"queue.enqueue_all({path})", exc)

    log.info("enqueued %d task(s)", count)
    return count


def execute_task(task: dict[str, Any], *, force: bool = False) -> Path | None:
    """Run a single queue task; returns output path on success."""
    path = Path(task["source_path"])
    task_type = task["type"]
    title = task.get("title")
    sh = task.get("source_hash") or compute_source_hash(path)

    if task_type == "long_music":
        return render.render_long_with_music(path, force=force, title=title, source_hash=sh)
    if task_type == "shorts":
        return render.render_variant(path, "shorts", force=force, source_hash=sh)
    if task_type == "long":
        return render.render_variant(path, "long", force=force, source_hash=sh)
    raise ValueError(f"unknown task type: {task_type}")


def run_queue(*, force: bool = False) -> dict[str, int]:
    """Process all pending tasks one by one; failures do not stop the batch."""
    log = get_logger("video-agent.queue")
    ensure_queue_dirs()
    registry.init_registry()

    stats = {"processed": 0, "success": 0, "failed": 0, "skipped": 0}
    pending_files = sorted(queue_dir("pending").glob("*.json"))

    log.info("run-queue: %d pending task(s)", len(pending_files))

    for task_file in pending_files:
        rendering_path = task_file
        task = load_task(task_file)
        source_name = Path(task.get("source_path", "?")).name
        log.info("processing task: %s type=%s", source_name, task.get("type"))

        try:
            rendering_path = move_task(task_file, "rendering")
            task["status"] = "rendering"
            task["started_at"] = utc_now()
            save_task(rendering_path, task)

            source = Path(task["source_path"])
            if not source.exists():
                raise FileNotFoundError(f"source missing: {source}")

            out = execute_task(task, force=force)
            stats["processed"] += 1

            if out and out.exists():
                task["status"] = "done"
                task["finished_at"] = utc_now()
                task["output_path"] = str(out)
                done_path = move_task(rendering_path, "done")
                save_task(done_path, task)
                registry.record_success(
                    source, out, task["type"], source_hash=task.get("source_hash")
                )
                quality_check.run_quality_check(out)
                stats["success"] += 1
                log.info("task done: %s → %s", source_name, out.name)
            else:
                raise RuntimeError("render returned no output")

        except Exception as exc:
            log_error(f"queue.run_queue({task.get('source_path')})", exc)
            stats["processed"] += 1
            stats["failed"] += 1
            task["status"] = "failed"
            task["finished_at"] = utc_now()
            task["error_message"] = str(exc)
            try:
                src_path = Path(task.get("source_path", ""))
                if src_path.exists():
                    registry.record_failure(
                        src_path,
                        task.get("type", "unknown"),
                        str(exc),
                        source_hash=task.get("source_hash"),
                    )
            except Exception as reg_exc:
                log_error("queue.run_queue.registry", reg_exc)

            try:
                if rendering_path.exists():
                    failed_path = move_task(rendering_path, "failed")
                else:
                    failed_path = queue_dir("failed") / task_file.name
                save_task(failed_path, task)
            except Exception as move_exc:
                log_error("queue.run_queue.move_failed", move_exc)

            log.error("task failed: %s — %s", source_name, exc)

    log.info("run-queue complete: %s", stats)
    return stats
