"""Per-video orchestration: extract -> stylize -> rife -> assemble -> cleanup.

Each stage is idempotent and records completion in the StateStore, so an
interrupted run resumes from the first incomplete stage. A JobLog captures the
source, frame count, per-stage durations, and any errors.
"""

from __future__ import annotations

import os

from . import assembler, extractor, rife_runner, stylizer
from .logger import JobLog, StateStore, get_logger

_LOG = get_logger()


def job_name(video_path: str) -> str:
    return os.path.splitext(os.path.basename(video_path))[0]


def process_video(cfg, video_path: str, state: StateStore,
                  force: bool = False, dry_run: bool = False) -> dict:
    """Run the full pipeline for one video. Returns a result dict."""
    job = job_name(video_path)
    frames_dir = cfg.job_frames(job)
    stylized_dir = cfg.job_stylized(job)
    rife_dir = cfg.job_rife(job)
    output_path = cfg.job_output(job)
    failed_log = os.path.join(cfg.logs_dir, f"{job}.failed_frames.txt")

    jlog = JobLog(cfg.logs_dir, job, video_path)
    state.set_status(job, "running", output=output_path, source=video_path)
    _LOG.info("=== job %s -> %s ===", job, output_path)

    info = extractor.probe(video_path)
    jlog.set("source_info", info)
    src_fps = float(cfg.get("extract.fps", 1))

    try:
        # 1. Extract -------------------------------------------------------
        if force or not state.stage_done(job, "extract"):
            with jlog.stage("extract"):
                frames = extractor.extract(
                    video_path, frames_dir, fps=src_fps,
                    long_edge=int(cfg.get("extract.long_edge", 0)),
                    force=force, dry_run=dry_run)
                jlog.set("frame_count", len(frames))
            state.mark_stage(job, "extract")
        else:
            jlog.set("frame_count", len(extractor.list_frames(frames_dir)))

        # 2. Stylize -------------------------------------------------------
        if force or not state.stage_done(job, "stylize"):
            with jlog.stage("stylize"):
                ok, fail = stylizer.stylize(
                    cfg, frames_dir, stylized_dir, force=force,
                    dry_run=dry_run, failed_log=failed_log)
                jlog.set("stylized_ok", ok)
                jlog.set("stylized_failed", fail)
                if ok == 0 and not dry_run:
                    raise stylizer.StylizeError("No frames stylized")
            state.mark_stage(job, "stylize")

        # 3. Interpolate (RIFE) -------------------------------------------
        if force or not state.stage_done(job, "rife"):
            with jlog.stage("rife"):
                count, mode = rife_runner.interpolate(
                    cfg, stylized_dir, rife_dir, src_fps=src_fps,
                    force=force, dry_run=dry_run)
                jlog.set("interpolated_frames", count)
                jlog.set("rife_mode", mode)
            state.mark_stage(job, "rife")

        # 4. Assemble ------------------------------------------------------
        if force or not state.stage_done(job, "assemble"):
            with jlog.stage("assemble"):
                assembler.assemble(cfg, rife_dir, output_path,
                                   source_video=video_path, dry_run=dry_run)
            state.mark_stage(job, "assemble")

    except Exception as exc:  # noqa: BLE001 - crash recovery: record + re-raise
        jlog.finish("failed")
        state.set_status(job, "failed", error=str(exc))
        _LOG.error("job %s FAILED: %s", job, exc)
        return {"job": job, "status": "failed", "error": str(exc)}

    # 5. Cleanup temp (optional) ------------------------------------------
    if not dry_run and cfg.get("runtime.cleanup_temp", True):
        assembler.cleanup([frames_dir, stylized_dir, rife_dir], dry_run=dry_run)

    jlog.finish("done")
    state.set_status(job, "done", output=output_path)
    _LOG.info("=== job %s DONE -> %s ===", job, output_path)
    return {"job": job, "status": "done", "output": output_path}


if __name__ == "__main__":
    import argparse

    from .config import load_config
    from .logger import setup_logging

    ap = argparse.ArgumentParser(description="Process a single video.")
    ap.add_argument("video", help="Path to an input .mp4")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--fps", type=float, help="Override extract fps")
    args = ap.parse_args()

    overrides = {"extract.fps": args.fps} if args.fps else {}
    _cfg = load_config(overrides=overrides)
    _cfg.ensure_dirs()
    setup_logging(_cfg.logs_dir)
    _state = StateStore(_cfg.logs_dir)
    res = process_video(_cfg, args.video, _state,
                        force=args.force, dry_run=args.dry_run)
    raise SystemExit(0 if res["status"] == "done" else 1)
