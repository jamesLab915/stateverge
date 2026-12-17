"""Queue watcher + batch runner + CLI entry point.

Responsibilities:
    * Watch `animated_queue` for new video files and process them.
    * Batch-process everything already in the queue.
    * Resume unfinished jobs after a crash/interruption (from state.json).
    * Single-file processing and global dry-run.

Videos are processed sequentially: ComfyUI inference is serialized by the
single MPS device, so running multiple stylization jobs at once would only
thrash the GPU. CPU-bound work inside stages can still use multiple workers
(runtime.workers).

CLI:
    python3 -m src.watcher --watch        # default: watch the queue forever
    python3 -m src.watcher --batch        # process current queue, then exit
    python3 -m src.watcher --once clip.mp4
    python3 -m src.watcher --resume       # finish interrupted jobs first
    python3 -m src.watcher --dry-run --batch
"""

from __future__ import annotations

import argparse
import os
import signal
import sys
import time

from .config import load_config
from .logger import StateStore, get_logger, setup_logging
from .pipeline import job_name, process_video

_LOG = get_logger()
VIDEO_EXTS = (".mp4", ".mov", ".m4v", ".mkv")
_STOP = False


def _handle_signal(signum, _frame):
    global _STOP
    _STOP = True
    _LOG.info("signal %s received; finishing current job then stopping...", signum)


def discover_videos(queue_dir: str) -> list[str]:
    out = []
    for name in sorted(os.listdir(queue_dir)):
        if name.startswith("."):
            continue
        if os.path.splitext(name)[1].lower() in VIDEO_EXTS:
            out.append(os.path.join(queue_dir, name))
    return out


def is_stable(path: str, wait: float) -> bool:
    """True if the file size is unchanged across `wait` seconds (fully copied)."""
    try:
        s1 = os.path.getsize(path)
    except OSError:
        return False
    time.sleep(min(wait, 2.0))
    try:
        s2 = os.path.getsize(path)
    except OSError:
        return False
    return s1 == s2 and s1 > 0


def archive_processed(cfg, video_path: str) -> None:
    if not cfg.get("runtime.archive_processed", True):
        return
    done_dir = os.path.join(cfg.queue_dir, "_done")
    os.makedirs(done_dir, exist_ok=True)
    try:
        os.replace(video_path, os.path.join(done_dir, os.path.basename(video_path)))
    except OSError as exc:
        _LOG.warning("could not archive %s: %s", video_path, exc)


def _run_one(cfg, state, video_path, force, dry_run) -> dict:
    res = process_video(cfg, video_path, state, force=force, dry_run=dry_run)
    if res["status"] == "done" and not dry_run:
        archive_processed(cfg, video_path)
    return res


def resume_unfinished(cfg, state, force, dry_run) -> None:
    jobs = state.unfinished()
    if not jobs:
        return
    _LOG.info("resuming %d unfinished job(s): %s", len(jobs), ", ".join(jobs))
    for job in jobs:
        src = state.get(job).get("source")
        if src and os.path.isfile(src):
            _run_one(cfg, state, src, force=force, dry_run=dry_run)
        else:
            _LOG.warning("cannot resume %s: source missing (%s)", job, src)


def run_batch(cfg, state, force, dry_run) -> int:
    videos = discover_videos(cfg.queue_dir)
    if not videos:
        _LOG.info("queue is empty: %s", cfg.queue_dir)
        return 0
    _LOG.info("batch: %d video(s) in queue", len(videos))
    failures = 0
    for v in videos:
        if _STOP:
            break
        if state.status(job_name(v)) == "done" and not force:
            _LOG.info("skip %s (already done)", os.path.basename(v))
            archive_processed(cfg, v)
            continue
        res = _run_one(cfg, state, v, force=force, dry_run=dry_run)
        failures += (res["status"] != "done")
    return failures


def run_watch(cfg, state, force, dry_run) -> int:
    poll = float(cfg.get("runtime.poll_seconds", 5))
    stable = float(cfg.get("runtime.stable_seconds", 5))
    _LOG.info("watching %s (poll %.0fs). Ctrl-C to stop.", cfg.queue_dir, poll)
    seen_done = set()
    while not _STOP:
        for v in discover_videos(cfg.queue_dir):
            if _STOP:
                break
            job = job_name(v)
            if state.status(job) == "done" or job in seen_done:
                archive_processed(cfg, v)
                continue
            if not is_stable(v, stable):
                _LOG.info("waiting for %s to finish copying...", os.path.basename(v))
                continue
            res = _run_one(cfg, state, v, force=force, dry_run=dry_run)
            if res["status"] == "done":
                seen_done.add(job)
        if _STOP:
            break
        time.sleep(poll)
    _LOG.info("watcher stopped.")
    return 0


def parse_args(argv):
    ap = argparse.ArgumentParser(
        prog="stateverge-anime-pipeline",
        description="Convert NYC driving footage into anime (local, MPS).")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--watch", action="store_true", help="Watch the queue (default).")
    mode.add_argument("--batch", action="store_true", help="Process the queue once.")
    mode.add_argument("--once", metavar="VIDEO", help="Process a single video file.")
    ap.add_argument("--resume", action="store_true",
                    help="Resume unfinished jobs before running the chosen mode.")
    ap.add_argument("--dry-run", action="store_true", help="Plan only; no heavy work.")
    ap.add_argument("--force", action="store_true", help="Ignore caches/redo stages.")
    ap.add_argument("--fps", type=float, help="Override extract fps.")
    ap.add_argument("--config", help="Path to config.yaml.")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])

    overrides = {}
    if args.fps:
        overrides["extract.fps"] = args.fps
    if args.dry_run:
        overrides["runtime.dry_run"] = True

    cfg = load_config(yaml_path=args.config, overrides=overrides)
    cfg.ensure_dirs()
    setup_logging(cfg.logs_dir)
    state = StateStore(cfg.logs_dir)

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    dry = cfg.dry_run
    if dry:
        _LOG.info("DRY-RUN mode: no frames/videos will be produced.")

    if args.resume:
        resume_unfinished(cfg, state, force=args.force, dry_run=dry)

    if args.once:
        res = _run_one(cfg, state, args.once, force=args.force, dry_run=dry)
        return 0 if res["status"] == "done" else 1
    if args.batch:
        return 1 if run_batch(cfg, state, args.force, dry) else 0
    # Default: watch.
    return run_watch(cfg, state, args.force, dry)


if __name__ == "__main__":
    raise SystemExit(main())
