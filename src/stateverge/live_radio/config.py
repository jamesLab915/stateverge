from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


class LiveRadioError(Exception):
    """Fail-fast error for live radio operations."""


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _resolve_path(raw: str | Path, *, base: Path | None = None) -> Path:
    p = Path(str(raw)).expanduser()
    if not p.is_absolute():
        p = (base or _repo_root()) / p
    return p.resolve()


@dataclass
class LiveRadioConfig:
    channel: str = "stateverge_music"
    channel_title: str = "StateVerge Music"
    youtube_channel_id: str = "UCmnxvL9-ei3jM2Br3wBhuUQ"
    video_pool_dir: Path = field(default_factory=lambda: Path("/Volumes/SV_CACHE/iphone air"))
    recursive_scan: bool = False
    music_dir: Path = field(
        default_factory=lambda: Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums")
    )
    output_dir: Path = field(default_factory=lambda: Path("/Volumes/SV_TRANSFER/live"))
    log_dir: Path = field(default_factory=lambda: Path("logs/live_radio"))
    youtube_rtmp_url: str = "rtmp://a.rtmp.youtube.com/live2"
    stream_key_env: str = "YOUTUBE_STREAM_KEY"
    video_extensions: tuple[str, ...] = (".mp4", ".mov", ".mkv")
    audio_extensions: tuple[str, ...] = (".mp3", ".m4a", ".wav", ".flac", ".aac")
    shuffle_music: bool = True
    shuffle_video: bool = False
    restart_on_failure: bool = True
    restart_delay_seconds: int = 30
    ffmpeg_video_bitrate: str = "4500k"
    ffmpeg_audio_bitrate: str = "128k"
    resolution: str = "1920x1080"
    fps: int = 30
    video_min_size_mb: float = 100.0
    video_min_duration_sec: float = 600.0
    video_min_width: int = 1920
    video_min_height: int = 1080
    prefer_landscape: bool = True
    audio_min_size_mb: float = 1.0
    audio_min_duration_sec: float = 30.0

    @property
    def log_file(self) -> Path:
        return self.log_dir / "live_radio.log"

    @property
    def playlist_path(self) -> Path:
        return self.output_dir / "live_music_playlist.txt"

    @property
    def resolution_wh(self) -> tuple[int, int]:
        parts = str(self.resolution).lower().split("x")
        if len(parts) != 2:
            raise LiveRadioError(f"invalid resolution: {self.resolution!r}")
        return int(parts[0]), int(parts[1])

    def stream_key(self) -> str:
        env_name = str(self.stream_key_env or "YOUTUBE_STREAM_KEY").strip()
        key = os.environ.get(env_name, "").strip()
        if not key:
            raise LiveRadioError(
                f"missing stream key: set environment variable {env_name} "
                f'(e.g. export {env_name}="xxxx-xxxx-xxxx-xxxx")'
            )
        return key

    def rtmp_url(self) -> str:
        base = str(self.youtube_rtmp_url or "").rstrip("/")
        if not base:
            raise LiveRadioError("youtube_rtmp_url is empty")
        return f"{base}/{self.stream_key()}"


def load_config(path: Path | None = None) -> LiveRadioConfig:
    root = _repo_root()
    cfg_path = _resolve_path(path or root / "config" / "live_radio.yaml")
    if not cfg_path.is_file():
        raise LiveRadioError(f"config not found: {cfg_path}")

    try:
        raw: dict[str, Any] = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    except OSError as exc:
        raise LiveRadioError(f"cannot read config: {cfg_path}") from exc
    except yaml.YAMLError as exc:
        raise LiveRadioError(f"invalid yaml: {cfg_path}") from exc

    def ext_tuple(key: str, default: tuple[str, ...]) -> tuple[str, ...]:
        vals = raw.get(key) or list(default)
        out = tuple(str(x).lower() if str(x).startswith(".") else f".{str(x).lower()}" for x in vals)
        return out or default

    out_dir = _resolve_path(raw.get("output_dir", "/Volumes/SV_TRANSFER/live"), base=root)
    log_dir = _resolve_path(raw.get("log_dir", "logs/live_radio"), base=root)

    return LiveRadioConfig(
        channel=str(raw.get("channel") or "stateverge_music"),
        channel_title=str(raw.get("channel_title") or "StateVerge Music"),
        youtube_channel_id=str(raw.get("youtube_channel_id") or "UCmnxvL9-ei3jM2Br3wBhuUQ"),
        video_pool_dir=_resolve_path(raw.get("video_pool_dir", "/Volumes/SV_CACHE/iphone air")),
        recursive_scan=bool(raw.get("recursive_scan", False)),
        music_dir=_resolve_path(raw.get("music_dir", "/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums")),
        output_dir=out_dir,
        log_dir=log_dir,
        youtube_rtmp_url=str(raw.get("youtube_rtmp_url") or "rtmp://a.rtmp.youtube.com/live2"),
        stream_key_env=str(raw.get("stream_key_env") or "YOUTUBE_STREAM_KEY"),
        video_extensions=ext_tuple("video_extensions", (".mp4", ".mov", ".mkv")),
        audio_extensions=ext_tuple("audio_extensions", (".mp3", ".m4a", ".wav", ".flac", ".aac")),
        shuffle_music=bool(raw.get("shuffle_music", True)),
        shuffle_video=bool(raw.get("shuffle_video", False)),
        restart_on_failure=bool(raw.get("restart_on_failure", True)),
        restart_delay_seconds=int(raw.get("restart_delay_seconds") or 30),
        ffmpeg_video_bitrate=str(raw.get("ffmpeg_video_bitrate") or "4500k"),
        ffmpeg_audio_bitrate=str(raw.get("ffmpeg_audio_bitrate") or "128k"),
        resolution=str(raw.get("resolution") or "1920x1080"),
        fps=int(raw.get("fps") or 30),
        video_min_size_mb=float(raw.get("video_min_size_mb") or 100),
        video_min_duration_sec=float(raw.get("video_min_duration_sec") or 600),
        video_min_width=int(raw.get("video_min_width") or 1920),
        video_min_height=int(raw.get("video_min_height") or 1080),
        prefer_landscape=bool(raw.get("prefer_landscape", True)),
        audio_min_size_mb=float(raw.get("audio_min_size_mb") or 1),
        audio_min_duration_sec=float(raw.get("audio_min_duration_sec") or 30),
    )
