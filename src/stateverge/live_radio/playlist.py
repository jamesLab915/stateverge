from __future__ import annotations

import random
from pathlib import Path

from stateverge.live_radio.config import LiveRadioConfig, LiveRadioError
from stateverge.live_radio.scanner import MediaItem


def _escape_concat_path(path: Path) -> str:
    """FFmpeg concat demuxer: file '/absolute/path'."""
    text = str(path.resolve())
    return text.replace("'", r"'\''")


def write_playlist(
    cfg: LiveRadioConfig,
    tracks: list[MediaItem],
    *,
    seed: int | None = None,
) -> Path:
    if not tracks:
        raise LiveRadioError("cannot write playlist: no tracks")

    ordered = list(tracks)
    if cfg.shuffle_music:
        rng = random.Random(seed)
        rng.shuffle(ordered)

    # Deduplicate by resolved path while preserving order.
    seen: set[str] = set()
    unique: list[MediaItem] = []
    for item in ordered:
        key = str(item.path)
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    if not unique:
        raise LiveRadioError("cannot write playlist: all tracks deduplicated away")

    cfg.output_dir.mkdir(parents=True, exist_ok=True)
    out = cfg.playlist_path
    lines = [f"file '{_escape_concat_path(item.path)}'" for item in unique]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out
