"""Safe cache cleanup — only ephemeral render artifacts."""

from __future__ import annotations

import shutil
from pathlib import Path

from agents.common import get_logger, log_error, resolve_path


def _clear_dir(path: Path) -> int:
    if not path.exists():
        return 0
    count = 0
    for item in path.iterdir():
        try:
            if item.is_file():
                item.unlink()
                count += 1
            elif item.is_dir():
                shutil.rmtree(item)
                count += 1
        except OSError as exc:
            log_error(f"cache_clean._clear_dir({item})", exc)
    return count


def clean_render_cache() -> dict[str, int]:
    """
    Remove only:
      cache/render_intermediate/
      cache/music_bed/
    Preserves scenes, subtitles, DB, output, queue.
    """
    log = get_logger("video-agent.cache_clean")
    cache = resolve_path("cache_dir")
    targets = {
        "render_intermediate": cache / "render_intermediate",
        "music_bed": cache / "music_bed",
    }
    stats: dict[str, int] = {}
    for name, path in targets.items():
        removed = _clear_dir(path)
        path.mkdir(parents=True, exist_ok=True)
        stats[name] = removed
        log.info("cleaned %s: %d item(s)", name, removed)
    return stats
