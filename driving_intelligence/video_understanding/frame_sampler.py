"""Sparse ffmpeg frame sampling — never decode whole 4K into RAM."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path
from typing import Any

from driving_intelligence.config import assert_derived_output, cache_root, load_config


def sample_frames(
    source: Path,
    *,
    video_id: str,
    duration_sec: float,
    interval_sec: float = 20.0,
    max_frames: int = 36,
    max_width: int = 640,
) -> list[dict[str, Any]]:
    cfg = load_config()
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    dest_dir = cache_root(cfg) / "frames" / video_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    if duration_sec <= 0:
        return []
    times: list[float] = []
    t = min(2.0, duration_sec * 0.02)
    while t < duration_sec - 0.5 and len(times) < max_frames:
        times.append(round(t, 3))
        t += max(1.0, interval_sec)
    if duration_sec > 10 and (not times or times[-1] < duration_sec * 0.85):
        times.append(round(max(0.0, duration_sec - 3.0), 3))
        times = times[:max_frames]

    out: list[dict[str, Any]] = []
    for ts in times:
        dest = dest_dir / f"t{int(ts * 10):07d}.jpg"
        try:
            assert_derived_output(source, dest)
        except Exception:
            continue
        if not dest.is_file():
            r = subprocess.run(
                [
                    ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", str(ts), "-i", str(source),
                    "-frames:v", "1", "-vf", f"scale={max_width}:-2",
                    str(dest),
                ],
                capture_output=True, text=True, timeout=60,
            )
            if r.returncode != 0 or not dest.is_file():
                continue
        out.append({"timestamp_sec": ts, "frame_path": str(dest)})
    return out


def window_for_time(duration: float, window_sec: float = 30.0) -> list[tuple[float, float]]:
    if duration <= 0:
        return []
    spans: list[tuple[float, float]] = []
    t = 0.0
    while t < duration:
        e = min(duration, t + window_sec)
        if e - t >= 2.0:
            spans.append((round(t, 3), round(e, 3)))
        t = e
    return spans


def content_hash(path: Path, size: int, mtime: float) -> str:
    return hashlib.sha1(f"{path.resolve()}|{size}|{mtime:.3f}|v3a".encode()).hexdigest()[:16]
