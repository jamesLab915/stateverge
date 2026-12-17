"""Music bed agent — pick, concat, and encode background music."""

from __future__ import annotations

import json
import random
from pathlib import Path

from agents import clip_selector, db
from agents.common import (
    ffprobe_bin,
    ffmpeg_bin,
    get_config,
    get_logger,
    log_error,
    resolve_music_dir,
    resolve_path,
    run_ffmpeg,
    safe_stem,
    write_json,
)

MUSIC_EXTENSIONS = {".mp3", ".m4a", ".wav", ".flac", ".aac"}
SHUFFLE_STATE_FILE = "music_shuffle_state.json"


class MusicLibraryError(Exception):
    """Raised when music_dir is missing or empty."""


def music_bed_dir() -> Path:
    d = resolve_path("cache_dir") / "music_bed"
    d.mkdir(parents=True, exist_ok=True)
    return d


def music_bed_path(video_path: Path) -> Path:
    return music_bed_dir() / f"{safe_stem(video_path)}.m4a"


def shuffle_state_path() -> Path:
    return resolve_path("cache_dir") / SHUFFLE_STATE_FILE


def is_macos_resource_file(path: Path) -> bool:
    return path.name.startswith("._")


def scan_music_library() -> list[Path]:
    """Scan music_dir for supported audio files; skip macOS ._ resource forks."""
    music_dir = resolve_music_dir()
    if not music_dir.exists():
        raise MusicLibraryError(
            f"music_dir not found: {music_dir}. Create it and add mp3/m4a/wav/flac/aac files."
        )
    tracks: list[Path] = []
    for p in sorted(music_dir.rglob("*")):
        if not p.is_file():
            continue
        if is_macos_resource_file(p):
            continue
        if p.suffix.lower() in MUSIC_EXTENSIONS:
            tracks.append(p.resolve())
    if not tracks:
        raise MusicLibraryError(
            f"no music files in {music_dir}. Add mp3, m4a, wav, flac, or aac (ignore ._ files)."
        )
    return tracks


def probe_duration(path: Path) -> float:
    cmd = [
        ffprobe_bin(),
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    proc = run_ffmpeg(cmd, timeout=120)
    if proc.returncode != 0:
        return 0.0
    try:
        return float((proc.stdout or "0").strip())
    except ValueError:
        return 0.0


def _load_shuffle_state() -> dict:
    p = shuffle_state_path()
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {"pool": [], "used": []}


def _save_shuffle_state(state: dict) -> None:
    write_json(shuffle_state_path(), state)


def _reshuffle_pool(library: list[Path]) -> list[str]:
    pool = [str(p) for p in library]
    random.shuffle(pool)
    return pool


def pick_next_track(library: list[Path]) -> Path:
    """Pick one track without repeat until library exhausted, then reshuffle."""
    cfg = get_config().get("music") or {}
    if not cfg.get("no_repeat_until_exhausted", True):
        return random.choice(library)

    state = _load_shuffle_state()
    pool: list[str] = state.get("pool") or []

    if not pool:
        pool = _reshuffle_pool(library)
        state["used"] = []
        get_logger("video-agent.music").info(
            "music pool reshuffled (%d track(s))", len(pool)
        )

    track_str = pool.pop(0)
    used: list[str] = state.get("used") or []
    used.append(track_str)
    state["pool"] = pool
    state["used"] = used
    _save_shuffle_state(state)
    return Path(track_str)


def pick_tracks_for_duration(target_duration: float) -> list[Path]:
    """Select enough tracks to cover target_duration (may concat multiple)."""
    library = scan_music_library()
    if target_duration <= 0:
        return [pick_next_track(library)]

    tracks: list[Path] = []
    total = 0.0
    safety = len(library) * 3 + 5
    while total < target_duration and safety > 0:
        safety -= 1
        track = pick_next_track(library)
        tracks.append(track)
        total += probe_duration(track)
    return tracks


def _write_concat_list(tracks: list[Path]) -> Path:
    cache = resolve_path("cache_dir") / "music_concat_lists"
    cache.mkdir(parents=True, exist_ok=True)
    list_path = cache / f"concat_{abs(hash(tuple(tracks))) & 0xFFFFFFFF:08x}.txt"
    lines = []
    for t in tracks:
        escaped = str(t).replace("'", "'\\''")
        lines.append(f"file '{escaped}'")
    list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return list_path


def build_music_bed(video_path: Path, duration: float) -> Path | None:
    """
    Build cache/music_bed/{video_id}.m4a for the given duration.
    Concatenates multiple tracks when the library songs are shorter than needed.
    """
    log = get_logger("video-agent.music")
    out = music_bed_path(video_path)
    cfg = get_config().get("music") or {}
    abr = cfg.get("audio_bitrate") or "192k"
    ff = ffmpeg_bin()

    try:
        tracks = pick_tracks_for_duration(duration)
        meta_path = out.with_suffix(".json")
        write_json(meta_path, {
            "video": str(video_path),
            "target_duration_sec": duration,
            "tracks": [str(t) for t in tracks],
        })

        if len(tracks) == 1:
            cmd = [
                ff, "-y", "-i", str(tracks[0]),
                "-t", str(duration),
                "-c:a", "aac", "-b:a", abr,
                str(out),
            ]
        else:
            concat_list = _write_concat_list(tracks)
            cmd = [
                ff, "-y", "-f", "concat", "-safe", "0",
                "-i", str(concat_list),
                "-t", str(duration),
                "-c:a", "aac", "-b:a", abr,
                str(out),
            ]

        proc = run_ffmpeg(cmd, timeout=3600)
        if proc.returncode != 0:
            log.error("music bed encode failed: %s", (proc.stderr or "")[-600:])
            return None
        if not out.exists() or out.stat().st_size == 0:
            log.error("music bed missing or empty: %s", out)
            return None
        log.info("music bed: %s → %s (%.1fs, %d track(s))", video_path.name, out.name, duration, len(tracks))
        return out
    except MusicLibraryError as exc:
        log_error(f"music.build_music_bed({video_path})", exc)
        log.error("%s", exc)
        return None
    except Exception as exc:
        log_error(f"music.build_music_bed({video_path})", exc)
        return None


def target_duration_for_video(path: Path) -> float:
    """Expected trimmed duration from clip plan, else DB / ffprobe."""
    plan = clip_selector.load_clip_plan(path, "long")
    if plan and plan.get("total_keep_sec"):
        return float(plan["total_keep_sec"])
    row = db.get_media(str(path))
    if row and row.get("duration"):
        return float(row["duration"])
    from agents.analyze import probe_video
    meta = probe_video(path)
    return float((meta or {}).get("duration") or 0)


def generate_music_bed_for(path: Path) -> Path | None:
    duration = target_duration_for_video(path)
    return build_music_bed(path, duration)


def generate_all_music_beds() -> int:
    """Build music beds for all landscape videos in the index."""
    log = get_logger("video-agent.music")
    cfg = get_config().get("music") or {}
    if not cfg.get("enabled", True):
        log.info("music disabled in config; skipping")
        return 0

    try:
        scan_music_library()
    except MusicLibraryError as exc:
        log_error("music.generate_all_music_beds", exc)
        log.error("%s", exc)
        return 0

    rows = db.list_media()
    count = 0
    for row in rows:
        path = Path(row["file_path"])
        if not path.exists():
            continue
        orient = row.get("orientation") or "landscape"
        if orient == "portrait":
            continue
        if generate_music_bed_for(path):
            count += 1
    log.info("generated %d music bed(s)", count)
    return count
