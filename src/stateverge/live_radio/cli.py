"""CLI: python -m stateverge.live_radio.cli <command>"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from stateverge.live_radio.config import LiveRadioError, load_config
from stateverge.live_radio.ffmpeg_runner import run_with_restart
from stateverge.live_radio.health import (
    HealthLevel,
    dry_run_summary,
    format_health_report,
    run_health,
    setup_logging,
)
from stateverge.live_radio.playlist import write_playlist
from stateverge.live_radio.scanner import scan_music, scan_videos, select_video


def _cmd_dry_run(args: argparse.Namespace) -> int:
    cfg = load_config(Path(args.config) if args.config else None)
    summary = dry_run_summary(cfg, seed=args.seed)
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        print(f"channel: {summary['channel']}")
        print(f"video: {summary['video']}")
        print(f"video_resolution: {summary['video_resolution']}")
        print(f"video_duration_sec: {summary['video_duration_sec']}")
        print(f"music_tracks: {summary['music_tracks']}")
        print(f"playlist: {summary['playlist']}")
        print(f"stream_key: {summary['stream_key']}")
        print(f"ffmpeg_cmd: {summary['ffmpeg_cmd']}")
    return 0


def _cmd_health(args: argparse.Namespace) -> int:
    cfg = load_config(Path(args.config) if args.config else None)
    report = run_health(cfg, require_stream_key=not args.allow_missing_key)
    print(format_health_report(report))
    if report.overall == HealthLevel.FAIL:
        return 1
    if report.overall == HealthLevel.WARN and args.strict:
        return 1
    return 0


def _cmd_start(args: argparse.Namespace) -> int:
    cfg = load_config(Path(args.config) if args.config else None)
    logger = setup_logging(cfg)
    logger.info("live_radio_start channel=%s", cfg.channel_title)

    report = run_health(cfg, require_stream_key=True)
    logger.info("health_overall=%s", report.overall.value)
    for check in report.checks:
        logger.info("health [%s] %s: %s", check.level.value, check.name, check.detail)
    if report.overall == HealthLevel.FAIL:
        logger.error("health check failed; aborting start")
        return 1

    videos = scan_videos(cfg, logger=logger)
    tracks = scan_music(cfg, logger=logger)
    video = select_video(cfg, videos, seed=args.seed)
    playlist = write_playlist(cfg, tracks, seed=args.seed)
    logger.info("selected_video=%s", video.path)
    logger.info("playlist=%s tracks=%d", playlist, len(tracks))

    run_with_restart(cfg, video=video, playlist=playlist, logger=logger)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stateverge.live_radio",
        description="StateVerge Music 24/7 YouTube Live Radio",
    )
    parser.add_argument("--config", help="Path to live_radio.yaml (default: config/live_radio.yaml)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_dry = sub.add_parser("dry-run", help="Scan pools, write playlist, print ffmpeg command")
    p_dry.add_argument("--json", action="store_true", help="Emit JSON summary")
    p_dry.add_argument("--seed", type=int, default=None, help="Shuffle seed")
    p_dry.set_defaults(func=_cmd_dry_run)

    p_health = sub.add_parser("health", help="Preflight checks (PASS/WARN/FAIL)")
    p_health.add_argument("--strict", action="store_true", help="Exit 1 on WARN")
    p_health.add_argument(
        "--allow-missing-key",
        action="store_true",
        help="Do not FAIL when stream key env is unset",
    )
    p_health.set_defaults(func=_cmd_health)

    p_start = sub.add_parser("start", help="Start live stream (blocks; restarts on failure)")
    p_start.add_argument("--seed", type=int, default=None, help="Shuffle seed for first playlist")
    p_start.set_defaults(func=_cmd_start)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except LiveRadioError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
