"""Lightweight object / structure flags. No YOLO download. Optional cv2 if present."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def analyze_objects(frames: list[dict[str, Any]]) -> dict[str, Any]:
    """Heuristic flags from brightness geometry — honest HEURISTIC, not detections."""
    n = 0
    dark_center = 0
    for fr in frames[:8]:
        fp = Path(str(fr.get("frame_path") or ""))
        if not fp.is_file():
            continue
        n += 1
        try:
            from PIL import Image, ImageStat

            im = Image.open(fp).convert("L")
            w, h = im.size
            # tunnel-ish: dark overall, brighter vanishing point not required
            mean = ImageStat.Stat(im).mean[0]
            mid = im.crop((w // 3, h // 3, 2 * w // 3, 2 * h // 3))
            mid_m = ImageStat.Stat(mid).mean[0]
            if mean < 45 and mid_m < 55:
                dark_center += 1
        except Exception:
            continue
    tunnel_like = n > 0 and dark_center / n >= 0.5
    return {
        "status": "OK",
        "backend": "OBJECT_BACKEND",
        "mode": "heuristic_no_yolo",
        "evidence_kind": "HEURISTIC",
        "tunnel_like": tunnel_like,
        "n_frames": n,
        "note": "no object detector downloaded; YOLO optional later",
    }
