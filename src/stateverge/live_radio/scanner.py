from __future__ import annotations

import json
import logging
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from stateverge.live_radio.config import LiveRadioConfig, LiveRadioError

IGNORE_NAMES = {".ds_store", "thumbs.db", "desktop.ini"}


@dataclass(frozen=True)
class MediaItem:
    path: Path
    duration_sec: float
    size_bytes: int
    width: int = 0
    height: int = 0


def _should_ignore(path: Path) -> bool:
    name = path.name
    if not name or name.startswith("._"):
        return True
    if name.lower() in IGNORE_NAMES:
        return True
    return False


def _ffprobe(path: Path) -> dict:
    try:
        proc = subprocess.run(
            [
                "ffprobe",
                "-v",
                "quiet",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise LiveRadioError(f"ffprobe failed for {path}: {exc}") from exc
    if proc.returncode != 0:
        raise LiveRadioError(f"ffprobe rejected file: {path}")
    try:
        return json.loads(proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise LiveRadioError(f"ffprobe returned invalid json: {path}") from exc


def _video_dims(probe: dict) -> tuple[int, int, float]:
    duration = float(probe.get("format", {}).get("duration") or 0.0)
    width = height = 0
    for stream in probe.get("streams") or []:
        if stream.get("codec_type") != "video":
            continue
        width = int(stream.get("width") or 0)
        height = int(stream.get("height") or 0)
        rot = int((stream.get("tags") or {}).get("rotate") or 0)
        if rot in (90, 270):
            width, height = height, width
        if not duration:
            duration = float(stream.get("duration") or 0.0)
        break
    return width, height, duration


def _audio_duration(probe: dict) -> float:
    duration = float(probe.get("format", {}).get("duration") or 0.0)
    if duration > 0:
        return duration
    for stream in probe.get("streams") or []:
        if stream.get("codec_type") == "audio":
            return float(stream.get("duration") or 0.0)
    return 0.0


def _iter_video_candidates(cfg: LiveRadioConfig) -> Iterable[Path]:
    root = cfg.video_pool_dir
    if not root.is_dir():
        raise LiveRadioError(f"video_pool_dir not found: {root}")
    if cfg.recursive_scan:
        raise LiveRadioError(
            "recursive_scan=true is not allowed for StateVerge Music live radio; "
            "set recursive_scan: false and use video_pool_dir root only"
        )
    for entry in sorted(root.iterdir()):
        if not entry.is_file():
            continue
        if _should_ignore(entry):
            continue
        if entry.suffix.lower() not in cfg.video_extensions:
            continue
        yield entry


def _iter_audio_candidates(cfg: LiveRadioConfig) -> Iterable[Path]:
    root = cfg.music_dir
    if not root.is_dir():
        raise LiveRadioError(f"music_dir not found: {root}")
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if _should_ignore(path):
            continue
        if path.suffix.lower() not in cfg.audio_extensions:
            continue
        yield path


def scan_videos(cfg: LiveRadioConfig, *, logger: logging.Logger | None = None) -> list[MediaItem]:
    log = logger or logging.getLogger(__name__)
    items: list[MediaItem] = []
    errors: list[str] = []
    min_bytes = int(cfg.video_min_size_mb * 1024 * 1024)

    for path in _iter_video_candidates(cfg):
        try:
            st = path.stat()
        except OSError as exc:
            errors.append(f"{path}: stat failed ({exc})")
            continue
        if st.st_size <= 0:
            errors.append(f"{path}: empty file")
            continue
        if st.st_size < min_bytes:
            errors.append(f"{path}: below min size {cfg.video_min_size_mb}MB")
            continue
        probe = _ffprobe(path)
        width, height, duration = _video_dims(probe)
        if duration < cfg.video_min_duration_sec:
            errors.append(f"{path}: duration {duration:.1f}s < {cfg.video_min_duration_sec}s")
            continue
        if width < cfg.video_min_width or height < cfg.video_min_height:
            errors.append(f"{path}: resolution {width}x{height} below minimum")
            continue
        if cfg.prefer_landscape and height > width:
            errors.append(f"{path}: portrait rejected ({width}x{height})")
            continue
        items.append(
            MediaItem(path=path.resolve(), duration_sec=duration, size_bytes=st.st_size, width=width, height=height)
        )

    log.info("video_scan pool=%s accepted=%d rejected=%d", cfg.video_pool_dir, len(items), len(errors))
    for msg in errors[:20]:
        log.debug("video_reject %s", msg)
    if not items:
        detail = errors[0] if errors else "no files in root directory"
        raise LiveRadioError(
            f"no valid videos in {cfg.video_pool_dir} (root-only scan). First issue: {detail}"
        )
    return items


def scan_music(cfg: LiveRadioConfig, *, logger: logging.Logger | None = None) -> list[MediaItem]:
    log = logger or logging.getLogger(__name__)
    items: list[MediaItem] = []
    errors: list[str] = []
    min_bytes = int(cfg.audio_min_size_mb * 1024 * 1024)
    seen: set[str] = set()

    for path in _iter_audio_candidates(cfg):
        key = str(path.resolve())
        if key in seen:
            continue
        seen.add(key)
        try:
            st = path.stat()
        except OSError as exc:
            errors.append(f"{path}: stat failed ({exc})")
            continue
        if st.st_size <= 0:
            errors.append(f"{path}: empty file")
            continue
        if st.st_size < min_bytes:
            errors.append(f"{path}: below min size {cfg.audio_min_size_mb}MB")
            continue
        probe = _ffprobe(path)
        duration = _audio_duration(probe)
        if duration < cfg.audio_min_duration_sec:
            errors.append(f"{path}: duration {duration:.1f}s < {cfg.audio_min_duration_sec}s")
            continue
        items.append(MediaItem(path=path.resolve(), duration_sec=duration, size_bytes=st.st_size))

    log.info("music_scan dir=%s accepted=%d rejected=%d", cfg.music_dir, len(items), len(errors))
    for msg in errors[:20]:
        log.debug("music_reject %s", msg)
    if not items:
        raise LiveRadioError(f"no valid music files in {cfg.music_dir}")
    return items


def select_video(cfg: LiveRadioConfig, videos: list[MediaItem], *, seed: int | None = None) -> MediaItem:
    if not videos:
        raise LiveRadioError("video list is empty")
    if cfg.shuffle_video:
        import random

        rng = random.Random(seed)
        return rng.choice(videos)
    ranked = sorted(videos, key=lambda v: (-v.width * v.height, -v.duration_sec, v.path.name))
    return ranked[0]
