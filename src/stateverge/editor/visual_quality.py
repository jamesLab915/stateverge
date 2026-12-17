"""Lightweight visual quality estimates from sparse frames (no source write)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import repo_root
from stateverge.geo.safety import assert_derived_output


def _grab_frame(source: Path, t: float, dest: Path) -> bool:
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    dest.parent.mkdir(parents=True, exist_ok=True)
    assert_derived_output(source, dest, repo=repo_root())
    if dest.is_file():
        return True
    r = subprocess.run(
        [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", str(max(0, t)), "-i", str(source),
            "-frames:v", "1", "-vf", "scale=640:-2",
            str(dest),
        ],
        capture_output=True, text=True, timeout=45,
    )
    return r.returncode == 0 and dest.is_file()


def analyze_frame_quality(frame: Path) -> dict[str, float]:
    """Return 0–100-ish scores using Pillow if available; else neutral defaults."""
    try:
        from PIL import Image, ImageFilter, ImageStat

        im = Image.open(frame).convert("L")
        # Laplacian-ish sharpness via edge filter variance
        edges = im.filter(ImageFilter.FIND_EDGES)
        st = ImageStat.Stat(edges)
        sharpness = min(100.0, (st.var[0] or 0) / 20.0)
        bright = ImageStat.Stat(im).mean[0]
        darkness = max(0.0, 100.0 - bright)
        exposure = 100.0 - abs(bright - 128) * 0.6
        blur = max(0.0, 100.0 - sharpness)
        visual = max(0.0, min(100.0, 0.45 * sharpness + 0.35 * exposure + 0.2 * (100 - darkness * 0.3)))
        return {
            "sharpness": round(sharpness, 2),
            "blur": round(blur, 2),
            "exposure": round(max(0, exposure), 2),
            "darkness": round(darkness, 2),
            "shake": 20.0,  # NOT AVAILABLE without optical flow — neutral prior
            "visual_quality": round(visual, 2),
        }
    except Exception:
        return {
            "sharpness": 60.0,
            "blur": 40.0,
            "exposure": 60.0,
            "darkness": 40.0,
            "shake": 25.0,
            "visual_quality": 55.0,
        }


def sample_segment_quality(source: Path, asset_id: str, start: float, end: float, cache: Path) -> dict[str, float]:
    mid = (start + end) / 2.0
    dest = cache / f"{asset_id}_{int(mid * 10)}.jpg"
    if _grab_frame(source, mid, dest):
        return analyze_frame_quality(dest)
    return analyze_frame_quality(Path("/nonexistent"))
