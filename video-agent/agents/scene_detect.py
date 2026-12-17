"""PySceneDetect scene boundary detection → scenes.csv."""

from __future__ import annotations

import csv
from pathlib import Path

from agents.common import get_config, get_logger, log_error, resolve_path, safe_stem


def cache_dir_for(path: Path) -> Path:
    cache = resolve_path("cache_dir") / safe_stem(path)
    cache.mkdir(parents=True, exist_ok=True)
    return cache


def scenes_csv_path(path: Path) -> Path:
    return cache_dir_for(path) / "scenes.csv"


def detect_scenes(path: Path) -> Path | None:
    """Run PySceneDetect ContentDetector and write scenes.csv."""
    log = get_logger("video-agent.scene_detect")
    out_csv = scenes_csv_path(path)
    cfg = get_config()
    sd_cfg = cfg.get("scene_detect") or {}
    threshold = float(sd_cfg.get("threshold") or 27.0)
    min_len = int(sd_cfg.get("min_scene_len_frames") or 15)

    try:
        from scenedetect import SceneManager, open_video
        from scenedetect.detectors import ContentDetector

        video = open_video(str(path))
        manager = SceneManager()
        manager.add_detector(ContentDetector(threshold=threshold, min_scene_len=min_len))
        manager.detect_scenes(video)
        scene_list = manager.get_scene_list()

        rows = []
        for i, (start, end) in enumerate(scene_list):
            rows.append({
                "scene_id": i,
                "start_sec": round(start.get_seconds(), 3),
                "end_sec": round(end.get_seconds(), 3),
                "duration_sec": round(end.get_seconds() - start.get_seconds(), 3),
            })

        with out_csv.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=["scene_id", "start_sec", "end_sec", "duration_sec"])
            writer.writeheader()
            writer.writerows(rows)

        log.info("scenes: %s → %d scene(s)", path.name, len(rows))
        return out_csv
    except Exception as exc:
        log_error(f"scene_detect.detect_scenes({path})", exc)
        return None


def load_scenes(path: Path) -> list[dict]:
    csv_path = scenes_csv_path(path)
    if not csv_path.exists():
        return []
    with csv_path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))
