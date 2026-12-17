"""Frame interpolation to the target frame rate.

Produces a frame sequence in `rife_dir` at the target fps from the stylized
frames (sampled at the source extract fps). Three modes:

    rife-ncnn-vulkan : use the RIFE binary (best quality, needs the tool)
    ffmpeg           : FFmpeg `minterpolate` motion interpolation (fallback)
    none             : duplicate frames to hit the target count (no interp)

`auto` tries the RIFE binary, then falls back to ffmpeg, then to none.

Note: interpolating from a low sample rate (e.g. 1 fps) up to 30 fps asks the
interpolator to invent ~29 in-between frames per second, which can morph fast
driving motion. For smooth driving output, raise `extract.fps` (6-10).
"""

from __future__ import annotations

import glob
import math
import os
import shutil
import subprocess

from .logger import get_logger

_LOG = get_logger()
FRAME_GLOB = "frame_*.png"
FRAME_PATTERN = "frame_%06d.png"


class RifeError(RuntimeError):
    pass


def _count(d: str) -> int:
    return len(glob.glob(os.path.join(d, FRAME_GLOB)))


def _multiplier(src_fps: float, target_fps: int) -> int:
    if src_fps <= 0:
        return 1
    return max(1, round(target_fps / src_fps))


def interpolate(cfg, stylized_dir: str, rife_dir: str, src_fps: float,
                force: bool = False, dry_run: bool = False) -> tuple[int, str]:
    """Interpolate stylized frames -> rife_dir at target fps.

    Returns (output_frame_count, mode_used).
    """
    target_fps = int(cfg.get("rife.target_fps", 30))
    mode = cfg.get("rife.mode", "auto")
    os.makedirs(rife_dir, exist_ok=True)

    frames = sorted(glob.glob(os.path.join(stylized_dir, FRAME_GLOB)))
    mult = _multiplier(src_fps, target_fps)
    target_count = max(len(frames), len(frames) * mult)

    if dry_run:
        _LOG.info("[dry-run] interpolate %d -> ~%d frames (mode=%s, x%d)",
                  len(frames), target_count, mode, mult)
        return target_count, f"dry-run:{mode}"

    if not frames:
        raise RifeError(f"No stylized frames in {stylized_dir}")

    if _count(rife_dir) and not force:
        return _count(rife_dir), "cached"
    if force:
        for f in glob.glob(os.path.join(rife_dir, FRAME_GLOB)):
            os.remove(f)

    order = ([mode] if mode != "auto" else ["rife-ncnn-vulkan", "ffmpeg", "none"])
    last_err = None
    for m in order:
        try:
            if m == "rife-ncnn-vulkan":
                if _run_rife(cfg, stylized_dir, rife_dir, target_count):
                    return _count(rife_dir), "rife-ncnn-vulkan"
            elif m == "ffmpeg":
                _run_ffmpeg(stylized_dir, rife_dir, src_fps, target_fps)
                return _count(rife_dir), "ffmpeg"
            elif m == "none":
                _duplicate(frames, rife_dir, mult)
                return _count(rife_dir), "none"
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            _LOG.warning("RIFE mode %s failed: %s", m, exc)
            continue

    raise RifeError(f"All interpolation modes failed. Last error: {last_err}")


def _run_rife(cfg, in_dir: str, out_dir: str, target_count: int) -> bool:
    binary = cfg.get("rife.binary", "rife-ncnn-vulkan")
    exe = shutil.which(binary) or (binary if os.path.isfile(binary) else None)
    if exe is None:
        return False
    cmd = [exe, "-i", in_dir, "-o", out_dir, "-n", str(target_count)]
    model_dir = cfg.get("rife.model_dir", "")
    if model_dir:
        cmd += ["-m", model_dir]
    _LOG.info("RIFE: %s", " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RifeError(proc.stderr.strip() or proc.stdout.strip() or "rife failed")
    if _count(out_dir) == 0:
        raise RifeError("RIFE produced no frames")
    return True


def _run_ffmpeg(in_dir: str, out_dir: str, src_fps: float, target_fps: int) -> None:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RifeError("ffmpeg not found")
    vf = (f"minterpolate=fps={target_fps}:mi_mode=mci:mc_mode=aobmc:"
          f"me_mode=bidir:vsbmc=1")
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
           "-framerate", str(src_fps),
           "-i", os.path.join(in_dir, FRAME_PATTERN),
           "-vf", vf,
           os.path.join(out_dir, FRAME_PATTERN)]
    _LOG.info("ffmpeg minterpolate -> %d fps", target_fps)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RifeError(f"ffmpeg minterpolate failed:\n{proc.stderr.strip()}")


def _duplicate(frames: list[str], out_dir: str, mult: int) -> None:
    """No-interp fallback: repeat each frame `mult` times to keep duration."""
    idx = 1
    for f in frames:
        for _ in range(mult):
            shutil.copy2(f, os.path.join(out_dir, FRAME_PATTERN % idx))
            idx += 1
