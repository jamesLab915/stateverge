"""Scene windows from duration — PySceneDetect optional, never required."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from driving_intelligence.video_understanding.frame_sampler import window_for_time


def detect_scenes(
    path: Path,
    duration_sec: float,
    *,
    window_sec: float = 30.0,
    use_pyscene: bool = False,
) -> list[dict[str, Any]]:
    bounds = window_for_time(duration_sec, window_sec=window_sec)
    if use_pyscene:
        try:
            from stateverge.editor.scene_segmenter import segment_timeline

            segs = segment_timeline(
                duration_sec, path=path, window_sec=window_sec,
                min_seg=8.0, max_seg=120.0, use_pyscene=True,
            )
            if segs:
                return segs
        except Exception:
            pass
    out = []
    for i, (a, b) in enumerate(bounds):
        out.append({
            "segment_id": f"s{i:04d}",
            "start_time": a,
            "end_time": b,
            "duration": round(b - a, 3),
        })
    return out
