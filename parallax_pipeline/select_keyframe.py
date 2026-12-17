"""Step 3: pick the sharpest stylized frame as the DepthFlow input.

Sharpness is measured by the variance of the Laplacian of each frame
(higher variance == more edge detail == sharper). The best frame is copied
to KEYFRAME_PATH.

OpenCV is used if available; otherwise a NumPy/Pillow fallback computes the
same Laplacian-variance metric so the step never hard-fails on a missing
optional dependency.
"""

from __future__ import annotations

import glob
import os
import shutil


class KeyframeError(RuntimeError):
    pass


def _laplacian_variance_cv2(path: str) -> float:
    import cv2  # type: ignore

    img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        return -1.0
    return float(cv2.Laplacian(img, cv2.CV_64F).var())


def _laplacian_variance_numpy(path: str) -> float:
    import numpy as np  # type: ignore
    from PIL import Image  # type: ignore

    img = Image.open(path).convert("L")
    arr = np.asarray(img, dtype=np.float64)
    if arr.size == 0:
        return -1.0
    kernel = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=np.float64)

    # 2D convolution via manual shifts (valid region) to avoid SciPy dependency.
    padded = np.pad(arr, 1, mode="edge")
    lap = (
        kernel[0, 1] * padded[:-2, 1:-1]
        + kernel[1, 0] * padded[1:-1, :-2]
        + kernel[1, 1] * padded[1:-1, 1:-1]
        + kernel[1, 2] * padded[1:-1, 2:]
        + kernel[2, 1] * padded[2:, 1:-1]
    )
    return float(lap.var())


def _laplacian_variance(path: str) -> float:
    try:
        return _laplacian_variance_cv2(path)
    except ImportError:
        return _laplacian_variance_numpy(path)


def select_keyframe(cfg: dict) -> str:
    """Score all stylized frames and copy the sharpest to cfg["KEYFRAME_PATH"].

    Returns the path of the selected source frame.
    """
    frames = sorted(glob.glob(os.path.join(cfg["STYLIZED_DIR"], "frame_*.png")))
    if not frames:
        raise KeyframeError(
            f"No stylized frames found in {cfg['STYLIZED_DIR']}. "
            "Run stylize_frames first."
        )

    best_path = None
    best_score = float("-inf")
    print(f"[keyframe] Scoring {len(frames)} stylized frames by sharpness...")

    for path in frames:
        score = _laplacian_variance(path)
        if score > best_score:
            best_score = score
            best_path = path

    if best_path is None:
        raise KeyframeError("Could not score any frames.")

    os.makedirs(os.path.dirname(cfg["KEYFRAME_PATH"]), exist_ok=True)
    shutil.copy2(best_path, cfg["KEYFRAME_PATH"])

    print(
        f"[keyframe] Selected {os.path.basename(best_path)} "
        f"(Laplacian variance = {best_score:.1f})"
    )
    print(f"[keyframe] Copied to {cfg['KEYFRAME_PATH']}")
    return best_path


if __name__ == "__main__":
    import sys
    from config import ensure_dirs, load_profile, resolve_paths

    if len(sys.argv) < 2:
        raise SystemExit("usage: python3 select_keyframe.py <input_video> [profile]")
    _cfg = load_profile(sys.argv[2] if len(sys.argv) > 2 else "anime")
    resolve_paths(_cfg, sys.argv[1])
    ensure_dirs(_cfg)
    select_keyframe(_cfg)
