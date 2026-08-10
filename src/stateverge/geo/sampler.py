"""Adaptive frame sampler — derived frames only; never writes source."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import repo_root
from stateverge.geo.paths import ensure_geo_dirs
from stateverge.geo.safety import assert_derived_output


def sample_frames(
    source: Path,
    asset_id: str,
    *,
    duration_sec: float,
    interval_sec: float = 15.0,
    max_width: int = 1280,
    max_frames: int = 120,
) -> list[dict[str, Any]]:
    """Extract sparse JPEG frames under data/geo/frames/<asset_id>/."""
    if duration_sec <= 0:
        return []
    root = repo_root()
    g = ensure_geo_dirs(root)
    out_dir = g / "frames" / asset_id
    out_dir.mkdir(parents=True, exist_ok=True)
    assert_derived_output(source, out_dir / "probe.jpg", repo=root)

    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    times: list[float] = []
    t = 0.0
    while t < duration_sec and len(times) < max_frames:
        times.append(t)
        t += max(interval_sec, 5.0)
    # always sample near end
    if duration_sec > 5 and (not times or times[-1] < duration_sec - 3):
        times.append(max(0.0, duration_sec - 2.0))

    frames: list[dict[str, Any]] = []
    for i, ts in enumerate(times[:max_frames]):
        dest = out_dir / f"f_{i:04d}_{int(ts)}s.jpg"
        assert_derived_output(source, dest, repo=root)
        if dest.is_file():
            frames.append({"timestamp_sec": ts, "frame_path": str(dest)})
            continue
        cmd = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", str(ts), "-i", str(source),
            "-frames:v", "1",
            "-vf", f"scale='min({max_width},iw)':-2",
            str(dest),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if r.returncode == 0 and dest.is_file():
            frames.append({"timestamp_sec": ts, "frame_path": str(dest)})
    return frames
