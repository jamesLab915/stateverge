#!/usr/bin/env python3
"""video-agent CLI — local automated video editing pipeline."""

from __future__ import annotations

import argparse
import sys

from agents.common import ensure_dirs, get_logger, log_error
from agents import workflow


COMMANDS = (
    "scan",
    "analyze",
    "music",
    "enqueue",
    "run-queue",
    "registry",
    "clean-cache",
    "render-long",
    "render-long-music",
    "render-shorts",
    "all",
)

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="video-agent",
        description="Local video auto-editing agent (FFmpeg + PySceneDetect + Whisper)",
    )
    p.add_argument(
        "command",
        choices=COMMANDS,
        help="pipeline step to run",
    )
    p.add_argument(
        "--force",
        action="store_true",
        help="re-render even if registry shows success (writes new output, never overwrites)",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    ensure_dirs()
    log = get_logger("video-agent.main")
    parser = build_parser()
    args = parser.parse_args(argv)
    force = bool(getattr(args, "force", False))

    try:
        if args.command == "scan":
            n = workflow.run_scan()
            log.info("scan complete: %d file(s) registered", n)
        elif args.command == "analyze":
            n = workflow.run_analyze()
            log.info("analyze complete: %d file(s)", n)
        elif args.command == "music":
            n = workflow.run_music()
            log.info("music complete: %d bed(s)", n)
        elif args.command == "enqueue":
            n = workflow.run_enqueue(force=force)
            log.info("enqueue complete: %d task(s)", n)
        elif args.command == "run-queue":
            stats = workflow.run_queue(force=force)
            log.info("run-queue complete: %s", stats)
        elif args.command == "registry":
            report = workflow.run_registry()
            print(report)
            log.info("registry listed")
        elif args.command == "clean-cache":
            stats = workflow.run_clean_cache()
            log.info("clean-cache complete: %s", stats)
        elif args.command == "render-long":
            n = workflow.run_render_long(force=force)
            log.info("render-long complete: %d file(s)", n)
        elif args.command == "render-long-music":
            n = workflow.run_render_long_music(force=force)
            log.info("render-long-music complete: %d file(s)", n)
        elif args.command == "render-shorts":
            n = workflow.run_render_shorts(force=force)
            log.info("render-shorts complete: %d file(s)", n)
        elif args.command == "all":
            stats = workflow.run_all(force=force)
            log.info("all complete: %s", stats)
        return 0
    except Exception as exc:
        log_error(f"main.{args.command}", exc)
        log.error("command failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
