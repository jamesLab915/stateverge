"""Orchestrate the full video-agent pipeline."""

from __future__ import annotations

from pathlib import Path

from agents import (
    analyze,
    audio_analyze,
    cache_clean,
    clip_selector,
    db,
    ingest,
    music,
    quality_check,
    queue,
    registry,
    render,
    scene_detect,
    subtitle,
)
from agents.common import ensure_dirs, get_logger, log_error, utc_now


def run_scan() -> int:
    ensure_dirs()
    rows = ingest.scan_and_register()
    return len(rows)


def run_analyze() -> int:
    """Probe + scene detect + audio + subtitles + clip plans."""
    log = get_logger("video-agent.workflow")
    ensure_dirs()
    db.init_db()
    ingest.scan_and_register()
    analyze.analyze_all()

    rows = db.list_media()
    done = 0
    for row in rows:
        path = Path(row["file_path"])
        if not path.exists():
            continue
        try:
            fresh = db.get_media(str(path)) or row
            scene_detect.detect_scenes(path)
            audio_analyze.analyze_audio(path)
            subtitle.generate_subtitles(path)

            orientation = fresh.get("orientation") or analyze.classify_orientation(
                int(fresh.get("width") or 0), int(fresh.get("height") or 0)
            )
            duration = float(fresh.get("duration") or 0)
            if duration <= 0:
                meta = analyze.probe_video(path)
                duration = float((meta or {}).get("duration") or 0)

            clip_selector.select_clips(path, orientation=orientation, duration=duration)
            db.update_media(str(path), status="analyzed", analyzed_at=utc_now())
            done += 1
        except Exception as exc:
            log_error(f"workflow.run_analyze({path})", exc)
            db.update_media(str(path), status="failed", error_message=str(exc))

    log.info("analyzed %d file(s)", done)
    return done


def run_music() -> int:
    ensure_dirs()
    db.init_db()
    return music.generate_all_music_beds()


def run_enqueue(*, force: bool = False) -> int:
    ensure_dirs()
    return queue.enqueue_all(force=force)


def run_queue(*, force: bool = False) -> dict:
    ensure_dirs()
    return queue.run_queue(force=force)


def run_registry() -> str:
    registry.init_registry()
    return registry.format_registry_report()


def run_clean_cache() -> dict:
    ensure_dirs()
    return cache_clean.clean_render_cache()


def run_render_long(*, force: bool = False) -> int:
    ensure_dirs()
    db.init_db()
    registry.init_registry()
    n = render.render_long_all(force=force)
    quality_check.check_all_outputs()
    return n


def run_render_long_music(*, force: bool = False) -> int:
    ensure_dirs()
    db.init_db()
    registry.init_registry()
    n = render.render_long_music_all(force=force)
    quality_check.check_all_outputs()
    return n


def run_render_shorts(*, force: bool = False) -> int:
    ensure_dirs()
    db.init_db()
    registry.init_registry()
    n = render.render_shorts_all(force=force)
    quality_check.check_all_outputs()
    return n


def run_all(*, force: bool = False) -> dict:
    """Full batch pipeline: scan → analyze → enqueue → run-queue."""
    log = get_logger("video-agent.workflow")
    stats = {
        "scanned": run_scan(),
        "analyzed": run_analyze(),
        "enqueued": run_enqueue(force=force),
        "queue": run_queue(force=force),
    }
    stats["quality_reports"] = len(quality_check.check_all_outputs())
    log.info("pipeline complete: %s", stats)
    return stats
