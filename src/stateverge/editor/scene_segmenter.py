"""Scene segmenter — 5s windows + optional PySceneDetect boundaries."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def _pyscene_boundaries(path: Path) -> list[tuple[float, float]] | None:
    try:
        # Prefer video-agent if importable; else skip
        import sys

        va = Path(__file__).resolve().parents[3] / "video-agent"
        if str(va) not in sys.path:
            sys.path.insert(0, str(va))
        from agents.scene_detect import detect_scenes, load_scenes  # type: ignore

        csv_path = detect_scenes(path)
        if not csv_path:
            return None
        scenes = load_scenes(path)
        out = []
        for s in scenes:
            out.append((float(s["start_sec"]), float(s["end_sec"])))
        return out or None
    except Exception:
        return None


def segment_timeline(
    duration_sec: float,
    *,
    path: Path | None = None,
    window_sec: float = 5.0,
    min_seg: float = 2.0,
    max_seg: float = 30.0,
    use_pyscene: bool = True,
) -> list[dict[str, Any]]:
    """Return ordered segments covering [0, duration)."""
    if duration_sec <= 0:
        return []
    bounds: list[tuple[float, float]] = []
    if use_pyscene and path is not None:
        ps = _pyscene_boundaries(path)
        if ps:
            # clamp / split long scenes to max_seg
            for a, b in ps:
                a = max(0.0, a)
                b = min(duration_sec, b)
                if b - a < min_seg:
                    continue
                t = a
                while t < b:
                    e = min(b, t + max_seg)
                    if e - t >= min_seg:
                        bounds.append((t, e))
                    t = e
    if not bounds:
        t = 0.0
        while t < duration_sec:
            e = min(duration_sec, t + window_sec)
            if e - t >= min_seg * 0.5:
                bounds.append((t, e))
            t = e
    # ensure coverage to end
    if bounds and bounds[-1][1] < duration_sec - 0.5:
        bounds.append((bounds[-1][1], duration_sec))

    segs = []
    for i, (a, b) in enumerate(bounds):
        segs.append(
            {
                "segment_id": f"s{i:04d}",
                "start_time": round(a, 3),
                "end_time": round(b, 3),
                "duration": round(b - a, 3),
            }
        )
    return segs
