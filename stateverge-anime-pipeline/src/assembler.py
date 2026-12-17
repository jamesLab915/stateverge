"""Reassemble interpolated frames into the final H.264 video, plus cleanup.

Encodes rife_dir/frame_%06d.png at the target fps to an MP4 (yuv420p,
+faststart). Optionally muxes the source audio track. Provides cleanup of the
per-job temp directories after a successful run.
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess

from .logger import get_logger

_LOG = get_logger()
FRAME_GLOB = "frame_*.png"
FRAME_PATTERN = "frame_%06d.png"


class AssembleError(RuntimeError):
    pass


def assemble(cfg, rife_dir: str, output_path: str, source_video: str | None = None,
             dry_run: bool = False) -> str:
    """Encode the frame sequence to `output_path`. Returns the output path."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None and not dry_run:
        raise AssembleError("ffmpeg not found. brew install ffmpeg")

    if not dry_run:
        frames = glob.glob(os.path.join(rife_dir, FRAME_GLOB))
        if not frames:
            raise AssembleError(f"No frames to assemble in {rife_dir}")

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    fps = int(cfg.get("rife.target_fps", 30))
    codec = cfg.get("assemble.codec", "libx264")
    crf = str(cfg.get("assemble.crf", 17))
    pix_fmt = cfg.get("assemble.pix_fmt", "yuv420p")
    preset = cfg.get("assemble.preset", "slow")
    mux_audio = bool(cfg.get("assemble.mux_audio", False)) and source_video

    cmd = [ffmpeg or "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
           "-framerate", str(fps),
           "-i", os.path.join(rife_dir, FRAME_PATTERN)]
    if mux_audio:
        cmd += ["-i", source_video]
    cmd += ["-c:v", codec, "-crf", crf, "-preset", preset,
            "-pix_fmt", pix_fmt, "-movflags", "+faststart", "-r", str(fps)]
    if mux_audio:
        cmd += ["-map", "0:v:0", "-map", "1:a:0?", "-c:a", "aac", "-b:a", "192k",
                "-shortest"]
    cmd += [output_path]

    if dry_run:
        _LOG.info("[dry-run] assemble: %s", " ".join(cmd))
        return output_path

    _LOG.info("assemble -> %s (%s, %dfps)", output_path, codec, fps)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise AssembleError(f"ffmpeg encode failed:\n{proc.stderr.strip()}")
    if not os.path.isfile(output_path):
        raise AssembleError("ffmpeg finished but no output file was produced")
    return output_path


def cleanup(job_dirs: list[str], dry_run: bool = False) -> None:
    """Remove per-job temp directories (frames/stylized/rife)."""
    for d in job_dirs:
        if d and os.path.isdir(d):
            if dry_run:
                _LOG.info("[dry-run] would remove %s", d)
            else:
                shutil.rmtree(d, ignore_errors=True)
                _LOG.info("cleaned up %s", d)
