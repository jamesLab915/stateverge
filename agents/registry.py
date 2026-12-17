"""Publish registry — track singles, mixes, and sleep renders."""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.config_loader import load_config

AUDIO_EXTS = {".mp3", ".m4a", ".wav", ".flac", ".aac"}


def _registry_path(cfg: dict[str, Any] | None = None) -> Path:
    c = cfg or load_config()
    return Path(str(c["cache_dir"])) / "music_publish_registry.json"


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_registry(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    path = _registry_path(cfg)
    if not path.is_file():
        return {"version": 2, "entries": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"version": 2, "entries": []}
    if not isinstance(data.get("entries"), list):
        data["entries"] = []
    data["version"] = 2
    return data


def save_registry(data: dict[str, Any], cfg: dict[str, Any] | None = None) -> Path:
    path = _registry_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    data["version"] = 2
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _norm_music_key(path: Path) -> str:
    try:
        return str(path.expanduser().resolve())
    except OSError:
        return str(path)


def is_music_published(music_file: Path, cfg: dict[str, Any] | None = None) -> bool:
    """True if used in a completed single render."""
    key = _norm_music_key(music_file)
    reg = load_registry(cfg)
    for e in reg.get("entries") or []:
        ctype = e.get("content_type") or "single"
        if ctype != "single":
            continue
        if e.get("music_file") == key and e.get("render_status") in ("completed", "rendered", "uploaded"):
            return True
    return False


def record_render(
    *,
    music_file: Path | None = None,
    output_file: Path,
    song_title: str,
    duration: float,
    source_videos: list[str],
    status: str = "rendered",
    cfg: dict[str, Any] | None = None,
    content_type: str = "single",
    persona: str | None = None,
    selected_music_files: list[str] | None = None,
    selected_materials: list[dict[str, Any]] | None = None,
    output_thumbnail: str | None = None,
    total_duration: float | None = None,
    render_status: str | None = None,
    created_at: str | None = None,
    quality_check: dict[str, Any] | None = None,
    inspiration_enabled: bool | None = None,
    inspiration_cache_file: str | None = None,
    inspiration_theme: str | None = None,
    opening_text: str | None = None,
    closing_text: str | None = None,
    shorts_quotes: list[str] | None = None,
    community_post: str | None = None,
    lyrics_enabled: bool | None = None,
    lyrics_file: str | None = None,
    lyrics_format: str | None = None,
    lyrics_line_count: int | None = None,
    inspiration_layer_enabled: bool | None = None,
    subtitle_layers: list[str] | None = None,
    package_enabled: bool | None = None,
    review_queue_dir: str | None = None,
    youtube_title: str | None = None,
    youtube_description: str | None = None,
    youtube_tags: list[str] | None = None,
    thumbnail_title: str | None = None,
    thumbnail_subtitle: str | None = None,
    detected_mood: str | None = None,
    lyrics_status: str | None = None,
    visual_mood_match_score: int | None = None,
    review_package_status: str | None = None,
    review_audit_at: str | None = None,
    review_status: str | None = None,
    review_notes: str | None = None,
    batch_run_id: str | None = None,
    batch_resume_skipped: bool | None = None,
    batch_error: str | None = None,
    lyrics_library_enabled: bool | None = None,
    lyrics_library_file: str | None = None,
    lyrics_imported: bool | None = None,
    lyrics_valid: bool | None = None,
    lyrics_coverage_snapshot: float | None = None,
    production_lineage_id: str | None = None,
) -> dict[str, Any]:
    reg = load_registry(cfg)
    final_status = render_status or status
    entry: dict[str, Any] = {
        "music_file": _norm_music_key(music_file) if music_file else None,
        "output_file": str(output_file),
        "song_title": song_title,
        "render_time": _utc(),
        "created_at": created_at or _utc(),
        "duration": round(float(duration), 3),
        "total_duration": round(float(total_duration or duration), 3),
        "source_videos": source_videos,
        "status": final_status,
        "render_status": final_status,
        "content_type": content_type,
        "persona": persona,
        "selected_music_files": selected_music_files or ([_norm_music_key(music_file)] if music_file else []),
        "selected_materials": selected_materials or [],
        "output_thumbnail": output_thumbnail,
        "quality_check": quality_check,
        "inspiration_enabled": inspiration_enabled,
        "inspiration_cache_file": inspiration_cache_file,
        "inspiration_theme": inspiration_theme,
        "opening_text": opening_text,
        "closing_text": closing_text,
        "shorts_quotes": shorts_quotes,
        "community_post": community_post,
        "lyrics_enabled": lyrics_enabled,
        "lyrics_file": lyrics_file,
        "lyrics_format": lyrics_format,
        "lyrics_line_count": lyrics_line_count,
        "inspiration_layer_enabled": inspiration_layer_enabled,
        "subtitle_layers": subtitle_layers,
        "package_enabled": package_enabled,
        "review_queue_dir": review_queue_dir,
        "youtube_title": youtube_title,
        "youtube_description": youtube_description,
        "youtube_tags": youtube_tags,
        "thumbnail_title": thumbnail_title,
        "thumbnail_subtitle": thumbnail_subtitle,
        "detected_mood": detected_mood,
        "lyrics_status": lyrics_status,
        "visual_mood_match_score": visual_mood_match_score,
        "review_package_status": review_package_status,
        "review_audit_at": review_audit_at,
        "review_status": review_status,
        "review_notes": review_notes,
        "batch_run_id": batch_run_id,
        "batch_resume_skipped": batch_resume_skipped,
        "batch_error": batch_error,
        "lyrics_library_enabled": lyrics_library_enabled,
        "lyrics_library_file": lyrics_library_file,
        "lyrics_imported": lyrics_imported,
        "lyrics_valid": lyrics_valid,
        "lyrics_coverage_snapshot": lyrics_coverage_snapshot,
        "production_lineage_id": production_lineage_id,
    }
    dedupe_key = str(output_file)
    entries = [e for e in reg.get("entries") or [] if e.get("output_file") != dedupe_key]
    entries.append(entry)
    reg["entries"] = entries
    save_registry(reg, cfg)
    return entry


def record_failed_render(
    *,
    output_file: Path,
    song_title: str,
    reason: str,
    cfg: dict[str, Any] | None = None,
    content_type: str = "single",
    persona: str | None = None,
    selected_music_files: list[str] | None = None,
    selected_materials: list[dict[str, Any]] | None = None,
    total_duration: float | None = None,
    quality_check: dict[str, Any] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    qc = dict(quality_check or {})
    qc["failure_reason"] = reason
    return record_render(
        output_file=output_file,
        song_title=song_title,
        duration=0.0,
        source_videos=[],
        status="failed",
        render_status="failed",
        cfg=cfg,
        content_type=content_type,
        persona=persona,
        selected_music_files=selected_music_files,
        selected_materials=selected_materials,
        total_duration=total_duration,
        quality_check=qc,
        **extra,
    )
