from __future__ import annotations

import logging
import shutil
import subprocess
import time
from pathlib import Path

from stateverge.live_radio.config import LiveRadioConfig, LiveRadioError
from stateverge.live_radio.scanner import MediaItem


def _require_tool(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise LiveRadioError(f"required tool not found in PATH: {name}")
    return path


def build_ffmpeg_command(cfg: LiveRadioConfig, *, video: MediaItem, playlist: Path) -> list[str]:
    if not video.path.is_file():
        raise LiveRadioError(f"video file missing: {video.path}")
    if not playlist.is_file():
        raise LiveRadioError(f"playlist file missing: {playlist}")

    w, h = cfg.resolution_wh
    rtmp = cfg.rtmp_url()

    vf = (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,"
        f"fps={cfg.fps},format=yuv420p"
    )

    return [
        _require_tool("ffmpeg"),
        "-hide_banner",
        "-loglevel",
        "info",
        "-re",
        "-stream_loop",
        "-1",
        "-i",
        str(video.path),
        "-f",
        "concat",
        "-safe",
        "0",
        "-stream_loop",
        "-1",
        "-i",
        str(playlist),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-b:v",
        cfg.ffmpeg_video_bitrate,
        "-maxrate",
        cfg.ffmpeg_video_bitrate,
        "-bufsize",
        str(int(float(cfg.ffmpeg_video_bitrate.rstrip("kKmM")) * 2)) + "k"
        if cfg.ffmpeg_video_bitrate.endswith("k")
        else "9000k",
        "-vf",
        vf,
        "-g",
        str(cfg.fps * 2),
        "-keyint_min",
        str(cfg.fps * 2),
        "-sc_threshold",
        "0",
        "-c:a",
        "aac",
        "-b:a",
        cfg.ffmpeg_audio_bitrate,
        "-ar",
        "44100",
        "-ac",
        "2",
        "-f",
        "flv",
        rtmp,
    ]


def command_summary(cmd: list[str]) -> str:
    safe: list[str] = []
    for part in cmd:
        if part.startswith("rtmp://"):
            safe.append("rtmp://***")
        else:
            safe.append(part)
    return " ".join(safe)


def run_stream(
    cfg: LiveRadioConfig,
    *,
    video: MediaItem,
    playlist: Path,
    logger: logging.Logger,
    restart_count: int = 0,
) -> int:
    cmd = build_ffmpeg_command(cfg, video=video, playlist=playlist)
    logger.info("ffmpeg_start restart=%d video=%s playlist=%s", restart_count, video.path, playlist)
    logger.info("ffmpeg_cmd=%s", command_summary(cmd))
    logger.info("stream_key: present")

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
    except OSError as exc:
        raise LiveRadioError(f"failed to start ffmpeg: {exc}") from exc

    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.rstrip()
        if line:
            logger.info("ffmpeg %s", line)

    code = proc.wait()
    if code != 0:
        raise LiveRadioError(f"ffmpeg exited with code {code}")
    return code


def run_with_restart(
    cfg: LiveRadioConfig,
    *,
    video: MediaItem,
    playlist: Path,
    logger: logging.Logger,
) -> None:
    restart_count = 0
    while True:
        try:
            run_stream(
                cfg,
                video=video,
                playlist=playlist,
                logger=logger,
                restart_count=restart_count,
            )
            logger.info("ffmpeg_exit clean")
            return
        except LiveRadioError as exc:
            logger.error("ffmpeg_failure %s", exc)
            if not cfg.restart_on_failure:
                raise
            restart_count += 1
            delay = max(1, int(cfg.restart_delay_seconds))
            logger.warning("restart_in %ss (count=%d)", delay, restart_count)
            time.sleep(delay)
