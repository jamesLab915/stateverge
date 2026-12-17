"""Shot selection for long-form driving: long natural shots, route first."""

from __future__ import annotations

from typing import Any


def select_shots(
    scenes: list[dict[str, Any]],
    *,
    min_shot: float = 20.0,
    median_min: float = 30.0,
    median_max: float = 120.0,
) -> list[dict[str, Any]]:
    """Coalesce adjacent usable scenes into long shots. Drop only bad/obstructed."""
    shots: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for sc in scenes:
        q = float(sc.get("visual_quality") or 50)
        stationary = str(sc.get("vehicle_motion") or "")
        drop = q < 28 or (stationary == "stopped_or_slow" and float(sc.get("duration") or 0) > 25)
        if drop:
            if cur:
                shots.append(cur)
                cur = None
            continue
        if cur is None:
            cur = _shot_from(sc)
            continue
        # continuity: same video, adjacent, no borough jump unless labeled transition
        if (
            sc.get("video_id") == cur.get("video_id")
            and abs(float(sc["start_time"]) - float(cur["end_time"])) <= 1.5
            and _same_progress(cur, sc)
        ):
            cur["end_time"] = float(sc["end_time"])
            cur["duration"] = round(cur["end_time"] - cur["start_time"], 3)
            cur["scene_ids"].append(sc["scene_id"])
            cur["visual_quality"] = min(float(cur.get("visual_quality") or 100), q) if q else cur.get("visual_quality")
        else:
            shots.append(cur)
            cur = _shot_from(sc)
    if cur:
        shots.append(cur)

    # split oversized shots at median_max
    split: list[dict[str, Any]] = []
    for sh in shots:
        dur = float(sh["duration"])
        if dur <= median_max * 1.5:
            split.append(sh)
            continue
        t = float(sh["start_time"])
        end = float(sh["end_time"])
        i = 0
        while t < end - min_shot:
            e = min(end, t + median_max)
            row = dict(sh)
            row["start_time"] = round(t, 3)
            row["end_time"] = round(e, 3)
            row["duration"] = round(e - t, 3)
            row["shot_id"] = f"{sh.get('shot_id', 'sh')}_{i}"
            split.append(row)
            t = e
            i += 1
    # drop micro
    return [s for s in split if float(s["duration"]) >= min_shot]


def _shot_from(sc: dict[str, Any]) -> dict[str, Any]:
    return {
        "shot_id": f"shot_{sc.get('scene_id')}",
        "video_id": sc.get("video_id"),
        "source_path": sc.get("source_path"),
        "start_time": float(sc["start_time"]),
        "end_time": float(sc["end_time"]),
        "duration": float(sc["duration"]),
        "scene_ids": [sc.get("scene_id")],
        "visual_quality": sc.get("visual_quality"),
        "borough": sc.get("borough"),
        "road_name": sc.get("road_name"),
        "reason": "keep_continuity",
    }


def _same_progress(a: dict[str, Any], b: dict[str, Any]) -> bool:
    ba, bb = a.get("borough"), b.get("borough")
    if ba and bb and ba != bb:
        return False
    return True
