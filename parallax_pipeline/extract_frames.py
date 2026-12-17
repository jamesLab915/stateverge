"""Step 1: extract frames from the source video with FFmpeg.

Frames are written as zero-padded PNGs (frame_0001.png ...) to cfg["FRAMES_DIR"]
at cfg["FPS"]. Safe to re-run: existing frames are detected and the extraction
is skipped unless `force=True`.
"""

from __future__ import annotations

import glob
import os
import shutil
import subprocess


class FrameExtractionError(RuntimeError):
    pass


def _check_ffmpeg(cfg: dict) -> None:
    if shutil.which(cfg["FFMPEG_BIN"]) is None:
        raise FrameExtractionError(
            f"FFmpeg not found ({cfg['FFMPEG_BIN']!r}). Install it with:\n"
            "    brew install ffmpeg"
        )


def _existing_frames(cfg: dict) -> list[str]:
    return sorted(glob.glob(os.path.join(cfg["FRAMES_DIR"], "frame_*.png")))


def extract_frames(cfg: dict, force: bool = False) -> int:
    """Extract frames to cfg["FRAMES_DIR"]. Returns the number of frames present.

    Resume behavior: if frames already exist and `force` is False, extraction
    is skipped and the existing count is returned.
    """
    _check_ffmpeg(cfg)

    input_video = cfg.get("INPUT_VIDEO", "")
    if not input_video or not os.path.isfile(input_video):
        raise FrameExtractionError(
            f"INPUT_VIDEO not found: {input_video!r}. Pass --input."
        )

    os.makedirs(cfg["FRAMES_DIR"], exist_ok=True)

    existing = _existing_frames(cfg)
    if existing and not force:
        print(f"[extract] {len(existing)} frames already present in "
              f"{cfg['FRAMES_DIR']} -- skipping (use --force to redo).")
        return len(existing)

    if force:
        for f in existing:
            os.remove(f)

    out_pattern = os.path.join(cfg["FRAMES_DIR"], "frame_%04d.png")

    filters = [f"fps={cfg['FPS']}"]
    long_edge = cfg.get("EXTRACT_LONG_EDGE", 0)
    if long_edge and long_edge > 0:
        # Cap the longest edge at `long_edge`, preserve aspect, keep even dims.
        filters.append(
            f"scale=w='if(gt(iw,ih),{long_edge},-2)':"
            f"h='if(gt(iw,ih),-2,{long_edge})'"
        )

    cmd = [
        cfg["FFMPEG_BIN"],
        "-hide_banner",
        "-loglevel", "error",
        "-y",
        "-i", input_video,
        "-vf", ",".join(filters),
        out_pattern,
    ]

    print(f"[extract] Extracting frames at {cfg['FPS']} fps -> {cfg['FRAMES_DIR']}")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise FrameExtractionError(
            f"FFmpeg failed (exit {proc.returncode}):\n{proc.stderr.strip()}"
        )

    frames = _existing_frames(cfg)
    if not frames:
        raise FrameExtractionError("No frames were produced. Check the input video.")

    print(f"[extract] Done. {len(frames)} frames written.")
    return len(frames)


if __name__ == "__main__":
    import sys
    from config import ensure_dirs, load_profile, resolve_paths

    if len(sys.argv) < 2:
        raise SystemExit("usage: python3 extract_frames.py <input_video> [profile]")
    _cfg = load_profile(sys.argv[2] if len(sys.argv) > 2 else "anime")
    resolve_paths(_cfg, sys.argv[1])
    ensure_dirs(_cfg)
    extract_frames(_cfg)
