"""Batch extend Trend Drive Suno clips to MV duration."""

from __future__ import annotations

import json
from pathlib import Path

from agents.config_loader import load_config
from agents.trend_drive.audio_extend import prepare_mv_audio, probe_duration
from agents.trend_drive.paths import CONFIG_PATH, trend_drive_paths


def extend_category(
    cfg: dict,
    category_folder: str,
    *,
    limit: int = 0,
) -> list[dict]:
    suno = Path(str(cfg["music_dir"]))
    folder = suno / category_folder
    if not folder.is_dir():
        raise FileNotFoundError(f"category folder missing: {folder}")

    paths = trend_drive_paths()
    cache = paths["cache"]
    work = cache / "audio_extend" / category_folder

    results: list[dict] = []
    files = sorted(p for p in folder.glob("*.mp3") if p.is_file() and not p.name.startswith("._"))
    if limit > 0:
        files = files[:limit]

    for mp3 in files:
        out, meta = prepare_mv_audio(mp3, cfg, work_dir=work)
        meta["file"] = mp3.name
        meta["extended_path"] = str(out)
        results.append(meta)
    return results
