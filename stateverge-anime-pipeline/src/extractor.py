"""Frame extraction with FFmpeg + source probing.

Extracts frames at a configurable sample rate to a per-job directory as
zero-padded PNGs (frame_000001.png ...). Idempotent: existing frames are
detected so an interrupted run resumes cleanly.
"""

from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess

FRAME_GLOB = "frame_*.png"
FRAME_PATTERN = "frame_%06d.png"


class ExtractError(RuntimeError):
    pass


def _require(bin_name: str) -> str:
    path = shutil.which(bin_name)
    if path is None:
        raise ExtractError(f"{bin_name} not found. Install FFmpeg: brew install ffmpeg")
    return path


def probe(video: str) -> dict:
    """Return {duration, fps, width, height, has_audio} for a video."""
    ffprobe = shutil.which("ffprobe")
    info = {"duration": 0.0, "fps": 0.0, "width": 0, "height": 0, "has_audio": False}
    if ffprobe is None:
        return info
    cmd = [ffprobe, "-v", "error", "-show_streams", "-show_format",
           "-of", "json", video]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return info
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return info
    info["duration"] = float(data.get("format", {}).get("duration", 0) or 0)
    for s in data.get("streams", []):
        if s.get("codec_type") == "video" and info["width"] == 0:
            info["width"] = int(s.get("width", 0) or 0)
            info["height"] = int(s.get("height", 0) or 0)
            rate = s.get("avg_frame_rate") or s.get("r_frame_rate") or "0/1"
            try:
                num, den = rate.split("/")
                info["fps"] = float(num) / float(den) if float(den) else 0.0
            except (ValueError, ZeroDivisionError):
                info["fps"] = 0.0
        if s.get("codec_type") == "audio":
            info["has_audio"] = True
    return info


def list_frames(frames_dir: str) -> list[str]:
    return sorted(glob.glob(os.path.join(frames_dir, FRAME_GLOB)))


def extract(video: str, frames_dir: str, fps: float, long_edge: int = 0,
            force: bool = False, dry_run: bool = False) -> list[str]:
    """Extract frames to `frames_dir`. Returns the list of frame paths."""
    ffmpeg = _require("ffmpeg")
    if not os.path.isfile(video):
        raise ExtractError(f"Input video not found: {video}")

    os.makedirs(frames_dir, exist_ok=True)
    existing = list_frames(frames_dir)
    if existing and not force:
        return existing
    if force:
        for f in existing:
            os.remove(f)

    filters = [f"fps={fps}"]
    if long_edge and long_edge > 0:
        filters.append(
            f"scale=w='if(gt(iw,ih),{long_edge},-2)':"
            f"h='if(gt(iw,ih),-2,{long_edge})'"
        )
    out_pattern = os.path.join(frames_dir, FRAME_PATTERN)
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
           "-i", video, "-vf", ",".join(filters), out_pattern]

    if dry_run:
        return [f"<dry-run> {' '.join(cmd)}"]

    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise ExtractError(f"FFmpeg failed (exit {proc.returncode}):\n{proc.stderr.strip()}")

    frames = list_frames(frames_dir)
    if not frames:
        raise ExtractError("No frames produced. Check the source video.")
    return frames
