"""Load music_channel_config.yaml with safe defaults."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

CODE_ROOT = Path(os.environ.get("STATEVERGE_ROOT", Path.home() / "StateVerge")).expanduser().resolve()
DEFAULT_CONFIG_PATH = CODE_ROOT / "config" / "music_channel_config.yaml"

DEFAULTS: dict[str, Any] = {
    "channel_name": "StateVerge Light",
    "tagline": "Music for Quiet Minds",
    "music_dir": "/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums",
    "video_sources": [
        "/Volumes/SV_CACHE/ferry",
    ],
    "video_sources_root_only": [
        "/Volumes/SV_CACHE/ferry",
    ],
    "output_dir": "/Volumes/SV_CACHE/stateverge_music_output",
    "mix_output_dir": "/Volumes/SV_CACHE/stateverge_music_output/mixes",
    "sleep_output_dir": "/Volumes/SV_CACHE/stateverge_music_output/sleep",
    "thumbnail_output_dir": "/Volumes/SV_CACHE/stateverge_music_output/thumbnails",
    "cache_dir": "/Volumes/SV_CACHE/stateverge_music_cache",
    "review_queue_dir": "/Volumes/SV_CACHE/stateverge_music_review",
    "lyrics_library_dir": "/Volumes/SV_CACHE/stateverge_lyrics_library",
    "lyrics_library_index": "/Volumes/SV_CACHE/stateverge_lyrics_library/lyrics_library_index.json",
    "missing_lyrics_csv": "/Volumes/SV_CACHE/stateverge_music_review/missing_lyrics.csv",
    "lyrics_report_json": "/Volumes/SV_CACHE/stateverge_music_review/lyrics_report.json",
    "lyrics_report_csv": "/Volumes/SV_CACHE/stateverge_music_review/lyrics_report.csv",
    "youtube_token_path": str(Path.home() / "StateVerge" / "data" / "youtube" / "token_music.json"),
    "youtube_client_secrets": str(Path.home() / "StateVerge" / ".secrets" / "youtube" / "client_secrets.json"),
    "youtube_category_id": "10",
    "rumble_upload_url": "https://rumble.com/upload.php",
    "rumble_login_url": "https://auth.rumble.com/?redirect_uri=https%3A%2F%2Frumble.com%2Fupload.php&lang=en_US",
    "rumble_browser_profile_dir": str(Path.home() / "StateVerge" / "data" / "rumble_browser_profile"),
    "rumble_primary_category": "Music",
    "rumble_secondary_category": "",
    "rumble_visibility": "private",
    "rumble_license": "Rumble Only",
    "rumble_channel": "",
    "rumble_upload_timeout_ms": 3600000,
    "rumble_nyc_channel": "StateVerge NYC",
    "rumble_nyc_visibility": "public",
    "rumble_nyc_category": "Travel",
    "rumble_nyc_youtube_channel_id": "UCqtKsGF2JGWQPYp0dgqB_hw",
    "rumble_nyc_registry": str(Path.home() / "StateVerge" / "data" / "rumble" / "nyc_mirror_registry.json"),
    "rumble_nyc_downloads_dir": str(Path.home() / "StateVerge" / "data" / "rumble" / "nyc_downloads"),
    "rumble_allowed_review_statuses": [
        "approved",
        "uploaded_private",
        "uploaded_unlisted",
        "uploaded_public",
        "published",
    ],
    "schedule_daily_limit": 3,
    "schedule_timezone": "America/New_York",
    "schedule_times": "08:00,14:00,20:00",
    "crossfade_sec": 2.0,
    "default_duration_mode": "song_length",
    "video_mode": "real_footage_first",
    "ai_image_ratio": 0.3,
    "real_footage_ratio": 0.7,
    "subtitle_style": "gentle_encouragement",
    "title_burn_enabled": True,
    "subtitle_burn_enabled": True,
    "inspiration_enabled": True,
    "inspiration_use_openai": False,
    "opening_inspiration_above_title": True,
    "opening_scripture_enabled": True,
    "upload_default_visibility": "public",
    "subtitle_language": "en",
    "lyrics_asr_enabled": True,
    "lyrics_asr_model": "medium",
    "lyrics_asr_language": "en",
    "lyrics_asr_initial_prompt": "English vocal song lyrics, clear singing voice.",
    "lyrics_asr_refresh": False,
    "lyrics_asr_prefetch_days": 2,
    "lyrics_asr_songs_per_day": 3,
    "mv_idle_prefetch_days": 2,
    "mv_idle_songs_per_day": 3,
    "subtitle_interval_min_sec": 8,
    "subtitle_interval_max_sec": 15,
    "title_burn_duration_sec": 10,
    "title_font_size": 96,
    "thumbnail_font_size": 72,
    "subtitle_font_size": 42,
    "inspiration_font_size": 64,
    "output_width": 1920,
    "output_height": 1080,
    "max_output_width": 3840,
    "music_volume": 1.0,
    "video_audio_muted": True,
}


def load_config(path: Path | None = None) -> dict[str, Any]:
    cfg_path = (path or DEFAULT_CONFIG_PATH).expanduser().resolve()
    out = dict(DEFAULTS)
    if not cfg_path.is_file():
        return out
    data = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    for key, val in data.items():
        out[key] = val
    return out
