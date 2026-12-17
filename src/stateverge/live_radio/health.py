from __future__ import annotations

import logging
import shutil
import subprocess
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from stateverge.live_radio.config import LiveRadioConfig, LiveRadioError
from stateverge.live_radio.ffmpeg_runner import build_ffmpeg_command, command_summary
from stateverge.live_radio.playlist import write_playlist
from stateverge.live_radio.scanner import scan_music, scan_videos, select_video


class HealthLevel(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass
class HealthCheck:
    name: str
    level: HealthLevel
    detail: str


@dataclass
class HealthReport:
    checks: list[HealthCheck] = field(default_factory=list)

    @property
    def overall(self) -> HealthLevel:
        if any(c.level == HealthLevel.FAIL for c in self.checks):
            return HealthLevel.FAIL
        if any(c.level == HealthLevel.WARN for c in self.checks):
            return HealthLevel.WARN
        return HealthLevel.PASS

    def add(self, name: str, level: HealthLevel, detail: str) -> None:
        self.checks.append(HealthCheck(name=name, level=level, detail=detail))


def _tool_ok(name: str) -> tuple[bool, str]:
    path = shutil.which(name)
    if not path:
        return False, f"{name} not found in PATH"
    try:
        proc = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"{name} failed version check: {exc}"
    if proc.returncode != 0:
        return False, f"{name} returned exit code {proc.returncode}"
    first = (proc.stdout or proc.stderr or "").splitlines()
    return True, first[0] if first else f"{name} ok"


def run_health(cfg: LiveRadioConfig, *, require_stream_key: bool = True) -> HealthReport:
    report = HealthReport()

    for tool in ("ffmpeg", "ffprobe"):
        ok, detail = _tool_ok(tool)
        report.add(tool, HealthLevel.PASS if ok else HealthLevel.FAIL, detail)

    if not cfg.video_pool_dir.is_dir():
        report.add("video_pool_dir", HealthLevel.FAIL, f"missing: {cfg.video_pool_dir}")
    else:
        try:
            videos = scan_videos(cfg)
            chosen = select_video(cfg, videos)
            report.add(
                "video_pool",
                HealthLevel.PASS,
                f"{len(videos)} valid root videos; selected {chosen.path.name} ({chosen.width}x{chosen.height})",
            )
        except LiveRadioError as exc:
            report.add("video_pool", HealthLevel.FAIL, str(exc))

    if not cfg.music_dir.is_dir():
        report.add("music_dir", HealthLevel.FAIL, f"missing: {cfg.music_dir}")
    else:
        try:
            tracks = scan_music(cfg)
            report.add("music_library", HealthLevel.PASS, f"{len(tracks)} valid tracks")
        except LiveRadioError as exc:
            report.add("music_library", HealthLevel.FAIL, str(exc))

    try:
        cfg.output_dir.mkdir(parents=True, exist_ok=True)
        probe = cfg.output_dir / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        report.add("output_dir", HealthLevel.PASS, f"writable: {cfg.output_dir}")
    except OSError as exc:
        report.add("output_dir", HealthLevel.FAIL, f"not writable: {cfg.output_dir} ({exc})")

    if require_stream_key:
        try:
            cfg.stream_key()
            report.add("stream_key", HealthLevel.PASS, f"{cfg.stream_key_env}: present")
        except LiveRadioError as exc:
            report.add("stream_key", HealthLevel.FAIL, str(exc))
    else:
        key = __import__("os").environ.get(cfg.stream_key_env, "").strip()
        if key:
            report.add("stream_key", HealthLevel.PASS, f"{cfg.stream_key_env}: present")
        else:
            report.add(
                "stream_key",
                HealthLevel.WARN,
                f"{cfg.stream_key_env} not set (ok for dry-run)",
            )

    if cfg.recursive_scan:
        report.add(
            "recursive_scan",
            HealthLevel.FAIL,
            "recursive_scan must be false for iphone air root-only policy",
        )
    else:
        report.add("recursive_scan", HealthLevel.PASS, "root-only scan enabled")

    return report


def format_health_report(report: HealthReport) -> str:
    lines = [f"overall: {report.overall.value}"]
    for check in report.checks:
        lines.append(f"  [{check.level.value}] {check.name}: {check.detail}")
    return "\n".join(lines)


def dry_run_summary(cfg: LiveRadioConfig, *, seed: int | None = None) -> dict[str, object]:
    videos = scan_videos(cfg)
    tracks = scan_music(cfg)
    video = select_video(cfg, videos, seed=seed)
    playlist = write_playlist(cfg, tracks, seed=seed)
    cmd = build_ffmpeg_command(cfg, video=video, playlist=playlist)
    return {
        "channel": cfg.channel_title,
        "video": str(video.path),
        "video_resolution": f"{video.width}x{video.height}",
        "video_duration_sec": video.duration_sec,
        "music_tracks": len(tracks),
        "playlist": str(playlist),
        "ffmpeg_cmd": command_summary(cmd),
        "stream_key": "present" if __import__("os").environ.get(cfg.stream_key_env, "").strip() else "missing",
    }


def setup_logging(cfg: LiveRadioConfig) -> logging.Logger:
    cfg.log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("stateverge.live_radio")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = logging.FileHandler(cfg.log_file, encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)
    return logger
