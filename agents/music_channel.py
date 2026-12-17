"""StateVerge Light music channel — scan, render, mix, sleep, inspiration."""
from __future__ import annotations

import argparse
import json
import random
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.config_loader import CODE_ROOT, load_config
from agents.inspiration_engine import generate_inspiration
from agents.lyrics_audit import run_lyrics_audit
from agents.lyrics_library import (
    add_lyrics,
    coverage_snapshot,
    import_lyrics_from_library,
    resolve_lyrics_for_music,
    run_lyrics_build,
    run_lyrics_report,
)
from agents.lyrics_loader import find_lyrics_for_music, find_lyrics_sidecar, load_lyrics_cues
from agents.material_scoring_engine import score_materials
from agents.mood_matcher import detect_mood, prefer_visuals_for_mood
from agents.mood_matching_engine import CATEGORY_TO_PERSONA, infer_persona, match_for_music
from agents.review_audit import is_package_complete, record_failed_package, run_review_audit
from agents.youtube_packager import package_batch, package_one, review_queue_root
from agents.youtube_uploader import upload_approved, validate_privacy
from agents.youtube_scheduler import schedule_approved
from agents.music_titles import mix_title, pick_song_title, slugify, youtube_title
from agents.music_video_renderer import (
    prepare_subtitle_layers,
    probe_duration,
    render_longform_video,
    render_music_video,
    scan_music,
    scan_videos,
)
from agents.registry import is_music_published, record_failed_render, record_render
from agents.title_cover_burn import export_thumbnail, title_display_lines

DURATION_MAP = {"30m": "mix_30m", "2h": "sleep_2h"}


@dataclass
class RenderOpts:
    use_ai_inspiration: bool = False
    refresh_inspiration: bool = False
    refresh_lyrics_asr: bool = False
    theme: str | None = None
    lyrics: str = "auto"  # auto | none | path
    lyrics_path: Path | None = None
    review_queue: bool = False
    resume: bool = False


def _batch_run_id() -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{ts}-{uuid.uuid4().hex[:8]}"


def _load_description_template() -> str:
    p = CODE_ROOT / "templates" / "stateverge_light_description.txt"
    if p.is_file():
        return p.read_text(encoding="utf-8").strip()
    return "Original music by StateVerge Light."


def _parse_lyrics_opts(lyrics: str | None) -> tuple[str, Path | None]:
    if not lyrics or lyrics == "auto":
        return "auto", None
    if lyrics == "none":
        return "none", None
    p = Path(lyrics).expanduser()
    return "path", p


def _registry_inspiration_fields(meta: dict[str, Any], opts: RenderOpts) -> dict[str, Any]:
    payload = meta.get("inspiration_payload") or {}
    lyrics_meta = meta.get("lyrics_meta") or {}
    return {
        "inspiration_enabled": opts.use_ai_inspiration,
        "inspiration_cache_file": payload.get("cache_file"),
        "inspiration_theme": payload.get("theme") or opts.theme,
        "opening_text": payload.get("opening_text"),
        "closing_text": payload.get("closing_text"),
        "shorts_quotes": payload.get("shorts_quotes"),
        "community_post": payload.get("community_post"),
        "lyrics_enabled": lyrics_meta.get("lyrics_enabled"),
        "lyrics_file": lyrics_meta.get("lyrics_file"),
        "lyrics_format": lyrics_meta.get("lyrics_format"),
        "lyrics_line_count": lyrics_meta.get("lyrics_line_count"),
        "inspiration_layer_enabled": meta.get("inspiration_layer_enabled"),
        "subtitle_layers": meta.get("subtitle_layers"),
    }


def _registry_lyrics_library_fields(meta: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    lyrics_meta = meta.get("lyrics_meta") or {}
    snap = coverage_snapshot(Path(str(cfg["music_dir"])), cfg=cfg)
    source = lyrics_meta.get("lyrics_source") or "none"
    lyrics_file = lyrics_meta.get("lyrics_file")
    return {
        "lyrics_library_enabled": bool(cfg.get("lyrics_library_dir")),
        "lyrics_library_file": lyrics_file if source == "library" else None,
        "lyrics_imported": source in ("library", "sidecar"),
        "lyrics_valid": bool(lyrics_meta.get("lyrics_enabled")),
        "lyrics_coverage_snapshot": snap.get("coverage_percent"),
    }


def _registry_package_fields(pkg: dict[str, Any]) -> dict[str, Any]:
    yt = pkg.get("youtube_metadata") or {}
    review = pkg.get("review_package") or {}
    return {
        "package_enabled": review.get("package_enabled") or review.get("status") == "packaged",
        "review_queue_dir": review.get("review_queue_dir"),
        "youtube_title": yt.get("youtube_title"),
        "youtube_description": yt.get("youtube_description"),
        "youtube_tags": yt.get("youtube_tags"),
        "thumbnail_title": yt.get("thumbnail_title"),
        "thumbnail_subtitle": yt.get("thumbnail_subtitle"),
        "detected_mood": yt.get("detected_mood") or pkg.get("detected_mood"),
        "lyrics_status": yt.get("lyrics_status") or pkg.get("lyrics_status"),
        "visual_mood_match_score": yt.get("visual_mood_match_score") or pkg.get("visual_mood_match_score"),
    }


def _apply_mood_visual_ranking(music: Path, match: dict[str, Any]) -> dict[str, Any]:
    materials = list(match.get("selected_materials") or [])
    visual = materials[0].get("path") if materials else None
    mood_info = detect_mood(music, visual_path=visual)
    if materials:
        ranked = prefer_visuals_for_mood(materials, str(mood_info.get("mood") or "hope"))
        match = dict(match)
        match["selected_materials"] = ranked
        match["selected_paths"] = [str(m["path"]) for m in ranked if m.get("path")]
        match["mood_match"] = mood_info
    return match


def _finalize_review_package(
    cfg: dict[str, Any],
    *,
    music: Path,
    meta: dict[str, Any],
    persona: str,
) -> dict[str, Any]:
    thumb = meta.get("output_thumbnail")
    return package_one(
        music_file=music,
        cfg=cfg,
        video_path=Path(str(meta["output_file"])),
        thumbnail_path=Path(str(thumb)) if thumb else None,
        render_report=meta,
        persona=persona,
        inspiration=meta.get("inspiration_payload"),
        use_openai=True,
        dry_run=False,
    )


def scan_libraries(cfg: dict[str, Any]) -> dict[str, Any]:
    music = scan_music(cfg["music_dir"])
    videos: list[Path] = []
    source_stats: dict[str, int] = {}
    for src in cfg.get("video_sources") or []:
        found = scan_videos([src], root_only=cfg.get("video_sources_root_only") or [])
        source_stats[str(src)] = len(found)
        videos.extend(found)
    published = sum(1 for m in music if is_music_published(m, cfg))
    return {
        "channel": cfg.get("channel_name"),
        "tagline": cfg.get("tagline"),
        "music_dir": str(cfg["music_dir"]),
        "music_files": len(music),
        "music_published": published,
        "music_unpublished": len(music) - published,
        "video_sources": source_stats,
        "video_files_total": len(videos),
        "output_dir": str(cfg["output_dir"]),
        "mix_output_dir": str(cfg.get("mix_output_dir")),
        "sleep_output_dir": str(cfg.get("sleep_output_dir")),
        "cache_dir": str(cfg["cache_dir"]),
        "personas": list(CATEGORY_TO_PERSONA.values()),
    }


def _pick_unpublished_music(cfg: dict[str, Any], *, allow_repeat: bool, rng: random.Random) -> Path | None:
    return _pick_batch_music(cfg, allow_repeat=allow_repeat, resume=False, rng=rng)


def _pick_batch_music(
    cfg: dict[str, Any],
    *,
    allow_repeat: bool,
    resume: bool,
    rng: random.Random,
    exclude_music: set[str] | None = None,
) -> Path | None:
    music = scan_music(cfg["music_dir"])
    if not music:
        return None
    excluded = exclude_music or set()
    candidates: list[Path] = []
    for m in music:
        key = str(m.expanduser().resolve())
        if key in excluded:
            continue
        if not allow_repeat and is_music_published(m, cfg):
            continue
        if resume:
            slug = slugify(pick_song_title(m, rng=rng))
            if is_package_complete(review_queue_root(cfg) / slug):
                continue
        candidates.append(m)
    if not candidates:
        return None
    return rng.choice(candidates)


def cmd_inspire(
    cfg: dict[str, Any],
    *,
    music: Path,
    theme: str | None,
    refresh: bool,
    duration_mode: str = "single",
    rng: random.Random,
) -> dict[str, Any]:
    music = music.expanduser().resolve()
    persona = infer_persona(music)
    dur = probe_duration(music) or 180.0
    match = match_for_music(music, cfg, target_duration=dur, rng=rng)
    tags = [t for m in (match.get("selected_materials") or []) for t in (m.get("tags") or [])]
    payload = generate_inspiration(
        music_file=music,
        persona=persona,
        duration_mode=duration_mode,
        material_tags=tags,
        mood_tags=[persona],
        video_duration=dur,
        theme=theme,
        cfg=cfg,
        refresh=refresh,
        use_openai=True,
    )
    return {"status": "ok", "music_file": str(music), "persona": persona, **payload}


def dry_run_one(
    cfg: dict[str, Any],
    *,
    music_path: Path | None = None,
    rng: random.Random | None = None,
    opts: RenderOpts | None = None,
) -> dict[str, Any]:
    r = rng or random.Random()
    o = opts or RenderOpts()
    lyrics_mode, lyrics_path = _parse_lyrics_opts(o.lyrics if o.lyrics_path is None else str(o.lyrics_path))

    music = music_path or _pick_unpublished_music(cfg, allow_repeat=False, rng=r)
    if music is None:
        return {"status": "blocked", "reason": "no_unpublished_music"}

    videos = scan_videos(cfg.get("video_sources") or [], root_only=cfg.get("video_sources_root_only") or [])
    title = pick_song_title(music, rng=r)
    sub_main, sub_tag = title_display_lines(title, cfg, rng=r)
    dur_guess = probe_duration(music) or 180.0
    persona = infer_persona(music)
    match = match_for_music(music, cfg, target_duration=dur_guess, rng=r)
    mat_tags = [t for m in (match.get("selected_materials") or []) for t in (m.get("tags") or [])]

    cfg_run = _apply_render_cfg_overrides(cfg, o)
    sub_layers = prepare_subtitle_layers(
        music_file=music,
        duration=dur_guess,
        duration_mode="single",
        cfg=cfg_run,
        persona=persona,
        material_tags=mat_tags,
        use_inspiration=o.use_ai_inspiration,
        refresh_inspiration=False,
        inspiration_theme=o.theme,
        lyrics_mode=lyrics_mode,
        lyrics_path=lyrics_path or o.lyrics_path,
        rng=r,
    )
    lyrics_meta = sub_layers.get("lyrics_meta") or {}
    inspiration = sub_layers.get("inspiration_payload") or {}

    resolved_path, lyrics_source = resolve_lyrics_for_music(music, cfg)
    sidecar = find_lyrics_sidecar(music)
    return {
        "status": "dry_run",
        "music_file": str(music),
        "persona": persona,
        "song_title": title,
        "youtube_title": youtube_title(title, rng=r),
        "youtube_description_preview": _load_description_template()[:240] + "...",
        "output_file": str(Path(str(cfg["output_dir"])) / f"{slugify(title)}.mp4"),
        "footage_candidates": len(videos),
        "sample_footage": [str(v) for v in r.sample(videos, min(3, len(videos)))] if videos else [],
        "matched_materials": match.get("selected_materials")[:5],
        "match_reasons": [m.get("match_reason") for m in match.get("selected_materials", [])[:5]],
        "title_burn": {"main": sub_main.upper(), "subtitle": sub_tag},
        "duration_sec": dur_guess,
        "lyrics_found": bool(lyrics_meta.get("lyrics_enabled")),
        "lyrics_file": str(resolved_path) if resolved_path else None,
        "lyrics_sidecar": str(sidecar) if sidecar else None,
        "lyrics_source": lyrics_source,
        "lyrics_format": lyrics_meta.get("lyrics_format"),
        "lyrics_line_count": lyrics_meta.get("lyrics_line_count", 0),
        "inspiration_enabled": o.use_ai_inspiration,
        "inspiration_cue_count": len(sub_layers.get("inspiration_cues") or []),
        "subtitle_layers": sub_layers.get("subtitle_layers") or [],
        "inspiration_preview": {
            "theme": inspiration.get("theme"),
            "opening_text": inspiration.get("opening_text"),
            "closing_text": inspiration.get("closing_text"),
            "thumbnail_subtitle": inspiration.get("thumbnail_subtitle"),
            "samples": [
                (x.get("text") or "").replace("\\N", " / ")
                for x in (inspiration.get("subtitle_lines") or [])[:4]
                if isinstance(x, dict)
            ],
        },
        "lyrics_preview": [
            c.text.replace("\\N", " / ") for c in (sub_layers.get("lyrics_cues") or [])[:4]
        ],
    }


def _record_batch_failure(
    cfg: dict[str, Any],
    *,
    music: Path,
    song_title: str,
    error: str,
    stage: str,
) -> dict[str, Any]:
    slug = slugify(song_title)
    return record_failed_package(
        song_slug=slug,
        music_file=music,
        error=error,
        stage=stage,
        cfg=cfg,
    )


def render_one(
    cfg: dict[str, Any],
    *,
    allow_repeat: bool = False,
    music_path: Path | None = None,
    rng: random.Random | None = None,
    opts: RenderOpts | None = None,
    batch_run_id: str | None = None,
    exclude_music: set[str] | None = None,
    output_path: Path | None = None,
    song_title_override: str | None = None,
    production_lineage_id: str | None = None,
) -> dict[str, Any]:
    r = rng or random.Random()
    o = opts or RenderOpts()
    lyrics_mode, lyrics_path = _parse_lyrics_opts(o.lyrics if o.lyrics_path is None else str(o.lyrics_path))

    music = music_path
    if music is None:
        music = _pick_batch_music(
            cfg,
            allow_repeat=allow_repeat,
            resume=o.resume,
            rng=r,
            exclude_music=exclude_music,
        )
    if music is None:
        reason = "no_eligible_music" if o.resume else "no_unpublished_music"
        return {"status": "blocked", "reason": reason}

    if not allow_repeat and is_music_published(music, cfg):
        return {"status": "skipped", "reason": "already_published", "music_file": str(music)}

    if music_path is None and o.resume:
        slug = slugify(pick_song_title(music, rng=r))
        if is_package_complete(review_queue_root(cfg) / slug):
            return {
                "status": "resume_skipped",
                "reason": "complete_review_package",
                "music_file": str(music),
                "song_slug": slug,
                "batch_resume_skipped": True,
            }

    persona = infer_persona(music)
    match = match_for_music(music, cfg, target_duration=probe_duration(music) or 180.0, rng=r)
    match = _apply_mood_visual_ranking(music, match)
    footage = [Path(p) for p in match.get("selected_paths") or []]
    if not footage:
        footage = scan_videos(cfg.get("video_sources") or [], root_only=cfg.get("video_sources_root_only") or [])
    if not footage:
        return {"status": "blocked", "reason": "no_video_sources"}

    mat_tags = [t for m in (match.get("selected_materials") or []) for t in (m.get("tags") or [])]
    title = song_title_override or pick_song_title(music, rng=r)
    cfg_run = _apply_render_cfg_overrides(cfg, o)
    try:
        from agents.trend_drive.mv_metadata import resolve_trend_drive_display

        td = resolve_trend_drive_display(music, cfg_run, rng=r)
        if td and not song_title_override:
            title = td["song_title"]
            cfg_run = {**cfg_run, "title_burn_subtitle": td["title_subtitle"]}
    except Exception:
        pass

    audio_meta: dict = {}
    try:
        from agents.trend_drive.mv_metadata import is_trend_drive_music
        from agents.trend_drive.audio_extend import prepare_mv_audio

        if is_trend_drive_music(music, cfg_run):
            cache = Path(str(cfg_run.get("cache_dir") or cfg.get("cache_dir") or "."))
            music, audio_meta = prepare_mv_audio(
                music,
                cfg_run,
                work_dir=cache / "audio_extend" / music.parent.name,
            )
    except Exception:
        pass

    meta = render_music_video(
        music_file=music,
        footage=footage,
        song_title=title,
        cfg=cfg_run,
        output_path=output_path,
        rng=r,
        duration_mode="single",
        persona=persona,
        use_inspiration=o.use_ai_inspiration,
        refresh_inspiration=o.refresh_inspiration,
        inspiration_theme=o.theme,
        lyrics_mode=lyrics_mode,
        lyrics_path=lyrics_path or o.lyrics_path,
        material_tags=mat_tags,
    )
    qc = meta.get("quality_check") or {}
    reg_extra = {
        **_registry_inspiration_fields(meta, o),
        **_registry_lyrics_library_fields(meta, cfg),
    }
    if production_lineage_id:
        reg_extra["production_lineage_id"] = production_lineage_id
        meta["production_lineage_id"] = production_lineage_id
    if not qc.get("ok"):
        fail_reason = "; ".join(qc.get("errors") or ["quality check failed"])
        failure_recorded = False
        if o.review_queue:
            _record_batch_failure(cfg, music=music, song_title=title, error=fail_reason, stage="qc")
            failure_recorded = True
        entry = record_failed_render(
            output_file=Path(meta["output_file"]),
            song_title=title,
            reason=fail_reason,
            cfg=cfg,
            content_type="single",
            persona=persona,
            selected_music_files=[str(music)],
            selected_materials=match.get("selected_materials"),
            total_duration=float(meta.get("total_duration") or 0),
            quality_check=qc,
            batch_run_id=batch_run_id,
            batch_error=fail_reason,
            review_package_status="broken",
            **reg_extra,
        )
        return {
            "status": "failed",
            "registry": entry,
            "batch_error": fail_reason,
            "music_file": str(music),
            "song_title": title,
            "failure_stage": "qc",
            "failure_recorded": failure_recorded,
            **meta,
        }

    pkg_extra: dict[str, Any] = {}
    review_pkg: dict[str, Any] | None = None
    if o.review_queue:
        try:
            review_pkg = _finalize_review_package(cfg, music=music, meta=meta, persona=persona)
            pkg_extra = _registry_package_fields(review_pkg)
            pkg_extra["review_package_status"] = (
                "complete" if review_pkg.get("status") == "packaged" else "incomplete"
            )
        except Exception as exc:
            fail_reason = str(exc)
            _record_batch_failure(cfg, music=music, song_title=title, error=fail_reason, stage="package")
            failure_recorded = True
            entry = record_failed_render(
                output_file=Path(meta["output_file"]),
                song_title=title,
                reason=fail_reason,
                cfg=cfg,
                content_type="single",
                persona=persona,
                selected_music_files=[str(music)],
                selected_materials=match.get("selected_materials"),
                total_duration=float(meta.get("total_duration") or meta["duration"]),
                quality_check=qc,
                batch_run_id=batch_run_id,
                batch_error=fail_reason,
                review_package_status="incomplete",
                **reg_extra,
                **pkg_extra,
            )
            return {
                "status": "failed",
                "registry": entry,
                "batch_error": fail_reason,
                "music_file": str(music),
                "song_title": title,
                "failure_stage": "package",
                "failure_recorded": failure_recorded,
                **meta,
            }

    entry = record_render(
        music_file=music,
        output_file=Path(meta["output_file"]),
        song_title=title,
        duration=float(meta["duration"]),
        source_videos=meta.get("source_videos") or [],
        cfg=cfg,
        content_type="single",
        persona=persona,
        selected_music_files=[str(music)],
        selected_materials=match.get("selected_materials"),
        output_thumbnail=meta.get("output_thumbnail"),
        total_duration=float(meta.get("total_duration") or meta["duration"]),
        render_status="completed",
        quality_check=qc,
        batch_run_id=batch_run_id,
        **reg_extra,
        **pkg_extra,
    )
    result = {
        "status": "rendered",
        "song_title": title,
        "youtube_title": youtube_title(title, rng=r),
        "registry": entry,
        **meta,
    }
    if audio_meta:
        result["audio_extend"] = audio_meta
    if review_pkg:
        result["review_package"] = review_pkg.get("review_package")
        result["youtube_metadata"] = review_pkg.get("youtube_metadata")
    return result


def render_batch(
    cfg: dict[str, Any],
    count: int,
    *,
    allow_repeat: bool = False,
    limit: int | None = None,
    resume: bool = False,
    fail_fast: bool = False,
    opts: RenderOpts | None = None,
) -> list[dict[str, Any]]:
    o = opts or RenderOpts()
    o.resume = resume
    batch_run_id = _batch_run_id()
    max_new = limit if limit is not None else count
    results: list[dict[str, Any]] = []
    r = random.Random()
    rendered_count = 0
    attempts = 0
    excluded_music: set[str] = set()
    max_attempts = max(max_new * 30, 30)

    while rendered_count < max_new:
        if attempts >= max_attempts:
            results.append({
                "status": "blocked",
                "reason": "max_attempts",
                "batch_run_id": batch_run_id,
            })
            break
        attempts += 1
        res = render_one(
            cfg,
            allow_repeat=allow_repeat,
            rng=r,
            opts=o,
            batch_run_id=batch_run_id,
            exclude_music=excluded_music,
        )
        res["batch_index"] = len(results) + 1
        res["batch_run_id"] = batch_run_id
        results.append(res)

        status = res.get("status")
        if status == "rendered":
            rendered_count += 1
            continue
        if status == "resume_skipped":
            continue
        if status == "skipped":
            continue
        if status == "failed":
            if res.get("music_file"):
                excluded_music.add(str(res["music_file"]))
            if o.review_queue and res.get("music_file") and not res.get("failure_recorded"):
                err = str(res.get("batch_error") or res.get("reason") or "render failed")
                _record_batch_failure(
                    cfg,
                    music=Path(str(res["music_file"])),
                    song_title=str(res.get("song_title") or "unknown"),
                    error=err,
                    stage=str(res.get("failure_stage") or "render"),
                )
            if fail_fast:
                break
            if _pick_batch_music(
                cfg,
                allow_repeat=allow_repeat,
                resume=o.resume,
                rng=r,
                exclude_music=excluded_music,
            ) is None:
                break
            continue
        if status == "blocked":
            break

    snap = coverage_snapshot(Path(str(cfg["music_dir"])), cfg=cfg)
    for res in results:
        res["lyrics_coverage_snapshot"] = snap.get("coverage_percent")

    return results


def dry_run_longform(
    cfg: dict[str, Any],
    *,
    duration: str,
    persona: str | None = None,
    rng: random.Random | None = None,
    opts: RenderOpts | None = None,
) -> dict[str, Any]:
    mode = DURATION_MAP.get(duration, duration)
    o = opts or RenderOpts()
    cfg_run = _apply_render_cfg_overrides(cfg, o)
    lyrics_mode, lyrics_path = _parse_lyrics_opts(o.lyrics if o.lyrics_path is None else str(o.lyrics_path))
    return render_longform_video(
        cfg=cfg_run,
        duration_mode=mode,
        persona=persona,
        rng=rng,
        dry_run=True,
        use_inspiration=o.use_ai_inspiration,
        refresh_inspiration=False,
        inspiration_theme=o.theme,
        lyrics_mode=lyrics_mode,
        lyrics_path=lyrics_path or o.lyrics_path,
    )


def render_longform(
    cfg: dict[str, Any],
    *,
    duration: str,
    persona: str | None = None,
    rng: random.Random | None = None,
    opts: RenderOpts | None = None,
) -> dict[str, Any]:
    mode = DURATION_MAP.get(duration, duration)
    o = opts or RenderOpts()
    cfg_run = _apply_render_cfg_overrides(cfg, o)
    lyrics_mode, lyrics_path = _parse_lyrics_opts(o.lyrics if o.lyrics_path is None else str(o.lyrics_path))
    meta = render_longform_video(
        cfg=cfg_run,
        duration_mode=mode,
        persona=persona,
        rng=rng,
        dry_run=False,
        use_inspiration=o.use_ai_inspiration,
        refresh_inspiration=o.refresh_inspiration,
        inspiration_theme=o.theme,
        lyrics_mode=lyrics_mode,
        lyrics_path=lyrics_path or o.lyrics_path,
    )
    if meta.get("status") != "rendered":
        if meta.get("status") == "blocked":
            return meta
        qc = meta.get("quality_check") or {}
        entry = record_failed_render(
            output_file=Path(str(meta.get("output_file") or "failed.mp4")),
            song_title=str(meta.get("title") or "untitled"),
            reason="; ".join(qc.get("errors") or ["render failed"]),
            cfg=cfg,
            content_type=str(meta.get("content_type") or mode),
            persona=meta.get("persona"),
            selected_music_files=meta.get("selected_music_files"),
            selected_materials=meta.get("selected_materials"),
            total_duration=float(meta.get("total_duration") or 0),
            quality_check=qc,
            **_registry_inspiration_fields(meta, o),
        )
        meta["registry"] = entry
        meta["status"] = "failed"
        return meta

    entry = record_render(
        output_file=Path(meta["output_file"]),
        song_title=str(meta.get("title") or mix_title()),
        duration=float(meta.get("duration") or 0),
        source_videos=meta.get("source_videos") or [],
        cfg=cfg,
        content_type=str(meta.get("content_type") or mode),
        persona=meta.get("persona"),
        selected_music_files=meta.get("selected_music_files"),
        selected_materials=meta.get("selected_materials"),
        output_thumbnail=meta.get("output_thumbnail"),
        total_duration=float(meta.get("total_duration") or 0),
        render_status="completed",
        quality_check=meta.get("quality_check"),
        **_registry_inspiration_fields(meta, o),
    )
    meta["registry"] = entry
    return meta


def lyrics_asr_prefetch_cmd(
    cfg: dict[str, Any],
    *,
    music_dir: Path | None = None,
    all_tracks: bool = False,
    limit: int | None = None,
    days: int | None = None,
    refresh: bool = False,
) -> dict[str, Any]:
    """Idle-time batch ASR — default caches ~2 days of upcoming renders."""
    from agents.lyrics_asr import prefetch_lyrics_asr

    root = music_dir or Path(str(cfg["music_dir"]))
    files = scan_music(root)
    if not files:
        return {"status": "blocked", "reason": "no_music_files", "music_dir": str(root)}

    files.sort(key=lambda p: (is_music_published(p, cfg), p.name))

    if all_tracks:
        target: int | None = None
    elif limit is not None and days is None:
        target = limit
    else:
        d = days if days is not None else int(cfg.get("lyrics_asr_prefetch_days") or 2)
        per_day = int(cfg.get("lyrics_asr_songs_per_day") or cfg.get("schedule_daily_limit") or 3)
        target = max(1, d * per_day)
        if limit is not None:
            target = min(target, limit)

    stats = prefetch_lyrics_asr(
        cfg,
        files,
        refresh=refresh,
        limit=limit,
        target_uncached=target,
    )
    stats["status"] = "ok"
    stats["prefetch_days"] = days or cfg.get("lyrics_asr_prefetch_days")
    stats["prefetch_target"] = target
    return stats


def make_thumbnail_cmd(cfg: dict[str, Any], *, video: Path, title: str, rng: random.Random | None = None) -> dict[str, Any]:
    out = export_thumbnail(video_path=video, title=title, cfg=cfg, rng=rng)
    return {"status": "ok", "title": title, "thumbnail": str(out)}


def _add_inspiration_args(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("--use-ai-inspiration", action="store_true")
    ap.add_argument("--refresh-inspiration", action="store_true")
    ap.add_argument("--refresh-lyrics-asr", action="store_true", help="Re-run faster-whisper ASR (ignore cache)")
    ap.add_argument("--theme", default=None)
    ap.add_argument("--lyrics", default="auto", help="auto | none | path to .srt/.lrc/.txt")
    ap.add_argument("--no-lyrics", action="store_true", help="Disable lyrics bottom layer")
    ap.add_argument("--review-queue", action="store_true", help="Copy publish-ready package to review queue")


def _apply_render_cfg_overrides(cfg: dict[str, Any], o: RenderOpts) -> dict[str, Any]:
    out = dict(cfg)
    if o.refresh_lyrics_asr:
        out["lyrics_asr_refresh"] = True
    return out


def _opts_from_args(args: argparse.Namespace) -> RenderOpts:
    lyrics = "none" if getattr(args, "no_lyrics", False) else getattr(args, "lyrics", "auto")
    return RenderOpts(
        use_ai_inspiration=bool(getattr(args, "use_ai_inspiration", False)),
        refresh_inspiration=bool(getattr(args, "refresh_inspiration", False)),
        refresh_lyrics_asr=bool(getattr(args, "refresh_lyrics_asr", False)),
        theme=getattr(args, "theme", None),
        lyrics=lyrics,
        review_queue=bool(getattr(args, "review_queue", False)),
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="StateVerge Light music channel production")
    sub = ap.add_subparsers(dest="command", required=True)

    sub.add_parser("scan", help="Scan music + footage libraries")
    sub.add_parser("score-materials", help="Score and cache video materials")

    p_audit = sub.add_parser("lyrics-audit", help="Audit lyrics coverage (sidecar + library)")
    p_audit.add_argument("--music-dir", type=Path, default=None)
    p_audit.add_argument("--report", type=Path, default=None, help="Optional JSON report path")

    p_build = sub.add_parser("lyrics-build", help="Build missing lyrics CSV + library dirs")
    p_build.add_argument("--music-dir", type=Path, default=None)

    p_import = sub.add_parser("lyrics-import", help="Import sidecar lyrics into lyrics library")
    p_import.add_argument("--music-dir", type=Path, default=None)

    p_add = sub.add_parser("lyrics-add", help="Add lyrics file to library and sidecar")
    p_add.add_argument("--music", type=Path, required=True)
    p_add.add_argument("--lyrics", type=Path, required=True)

    p_report = sub.add_parser("lyrics-report", help="Full lyrics coverage report (JSON + CSV)")
    p_report.add_argument("--music-dir", type=Path, default=None)

    p_mv_idle = sub.add_parser(
        "mv-idle-prefetch",
        help="When machine is idle, render MVs into review queue (~2 days buffer)",
    )
    p_mv_idle.add_argument("--force", action="store_true", help="Skip idle gate (manual run)")
    p_mv_idle.add_argument("--dry-run", action="store_true", help="Show plan without rendering")
    p_mv_idle.add_argument("--days", type=int, default=None, help="Buffer days (default: config, usually 2)")
    p_mv_idle.add_argument("--limit", type=int, default=None, help="Max MVs to render this run")
    p_mv_idle.add_argument("--all", action="store_true", dest="all_pending", help="Render all pending (ignore buffer target)")
    p_mv_idle.add_argument("--no-asr-prefetch", action="store_true", help="Skip lyrics ASR warm-up before render")

    p_idle_diag = sub.add_parser("idle-diagnose", help="Check if machine is idle enough for MV prefetch")

    p_asr = sub.add_parser(
        "lyrics-asr-prefetch",
        help="Pre-cache faster-whisper ASR (medium) for upcoming MV renders",
    )
    p_asr.add_argument("--music-dir", type=Path, default=None)
    p_asr.add_argument(
        "--all",
        action="store_true",
        help="Prefetch entire uncached music library (not just 2-day buffer)",
    )
    p_asr.add_argument("--days", type=int, default=None, help="Days of buffer (default: config, usually 2)")
    p_asr.add_argument("--limit", type=int, default=None, help="Cap tracks processed this run")
    p_asr.add_argument(
        "--refresh",
        action="store_true",
        help="Re-transcribe even if cache exists (e.g. after model upgrade)",
    )

    p_review = sub.add_parser("review-audit", help="Audit review queue packages + CSV sheet")
    p_review.add_argument(
        "--review-dir",
        type=Path,
        default=None,
        help="Review queue root (default: review_queue_dir from config)",
    )

    p_pkg_one = sub.add_parser("package-one", help="Build publish-ready review package for one song")
    p_pkg_one.add_argument("--music", type=Path, required=True)
    p_pkg_one.add_argument("--video", type=Path, default=None)
    p_pkg_one.add_argument("--dry-run", action="store_true")

    p_pkg_batch = sub.add_parser("package-batch", help="Build review packages for a music directory")
    p_pkg_batch.add_argument("--music-dir", type=Path, required=True)
    p_pkg_batch.add_argument("--limit", type=int, default=None)
    p_pkg_batch.add_argument("--dry-run", action="store_true")

    p_inspire = sub.add_parser("inspire", help="Generate inspiration JSON for a track")
    p_inspire.add_argument("--music", type=Path, required=True)
    p_inspire.add_argument("--theme", default=None)
    p_inspire.add_argument("--refresh-inspiration", action="store_true")

    p_dry = sub.add_parser("dry-run", help="Preview next single render")
    p_dry.add_argument("--music", type=Path, default=None, help="Specific music file")
    _add_inspiration_args(p_dry)

    p_mix_dry = sub.add_parser("dry-run-mix", help="Preview 30m mix plan")
    p_mix_dry.add_argument("--duration", default="30m", choices=["30m"])
    _add_inspiration_args(p_mix_dry)

    p_sleep_dry = sub.add_parser("dry-run-sleep", help="Preview 2h sleep plan")
    p_sleep_dry.add_argument("--duration", default="2h", choices=["2h"])
    _add_inspiration_args(p_sleep_dry)

    p_mix = sub.add_parser("render-mix", help="Render 30 minute mix")
    p_mix.add_argument("--duration", default="30m", choices=["30m"])
    p_mix.add_argument("--persona", default=None)
    _add_inspiration_args(p_mix)

    p_sleep = sub.add_parser("render-sleep", help="Render 2 hour sleep video")
    p_sleep.add_argument("--duration", default="2h", choices=["2h"])
    p_sleep.add_argument("--persona", default=None)
    _add_inspiration_args(p_sleep)

    p_thumb = sub.add_parser("make-thumbnail", help="Export thumbnail JPG")
    p_thumb.add_argument("--video", type=Path, required=True)
    p_thumb.add_argument("--title", required=True)

    p_one = sub.add_parser("render-one", help="Render one unpublished song video")
    p_one.add_argument("--allow-repeat", action="store_true")
    p_one.add_argument("--music", type=Path, default=None)
    _add_inspiration_args(p_one)

    p_batch = sub.add_parser("render-batch", help="Render N videos")
    p_batch.add_argument("--count", type=int, default=1)
    p_batch.add_argument("--limit", type=int, default=None, help="Max songs to render/package this run")
    p_batch.add_argument("--resume", action="store_true", help="Skip songs with complete review packages")
    p_batch.add_argument("--fail-fast", action="store_true", help="Stop batch on first failure")
    p_batch.add_argument("--allow-repeat", action="store_true")
    _add_inspiration_args(p_batch)

    p_upload = sub.add_parser("upload-approved", help="Upload approved review packages (public by default)")
    p_upload.add_argument("--privacy", default="public", choices=["private", "unlisted", "public"])
    p_upload.add_argument("--review-dir", type=Path, default=None)
    p_upload.add_argument("--limit", type=int, default=None)
    p_upload.add_argument("--dry-run", action="store_true")
    p_upload.add_argument("--force", action="store_true", help="Re-upload even if already in upload registry")
    p_upload.add_argument("--fail-fast", action="store_true")

    p_schedule = sub.add_parser(
        "schedule-approved",
        help="Schedule approved review packages for daily YouTube publishing",
    )
    p_schedule.add_argument("--daily-limit", type=int, default=None)
    p_schedule.add_argument("--limit", type=int, default=None)
    p_schedule.add_argument("--start-date", default=None, help="YYYY-MM-DD (default: tomorrow)")
    p_schedule.add_argument("--timezone", default=None, help="IANA timezone (default: America/New_York)")
    p_schedule.add_argument("--times", default=None, help="Comma-separated HH:MM slots matching daily-limit")
    p_schedule.add_argument(
        "--privacy",
        default="private_until_schedule",
        choices=["private_until_schedule", "private"],
    )
    p_schedule.add_argument("--review-dir", type=Path, default=None)
    p_schedule.add_argument("--dry-run", action="store_true")
    p_schedule.add_argument("--force", action="store_true")
    p_schedule.add_argument("--fail-fast", action="store_true")

    ap.add_argument("--config", type=Path, default=None)
    args = ap.parse_args(argv)
    cfg = load_config(args.config)
    rng = random.Random()
    opts = _opts_from_args(args)

    if args.command == "scan":
        print(json.dumps(scan_libraries(cfg), indent=2, ensure_ascii=False))
        return 0
    if args.command == "score-materials":
        print(json.dumps(score_materials(cfg), indent=2, ensure_ascii=False))
        return 0
    if args.command == "lyrics-audit":
        music_dir = args.music_dir or Path(str(cfg["music_dir"]))
        report_path = args.report or Path(str(cfg["cache_dir"])) / "lyrics_audit_report.json"
        report = run_lyrics_audit(music_dir, cfg=cfg, report_path=report_path)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    if args.command == "lyrics-build":
        music_dir = args.music_dir or Path(str(cfg["music_dir"]))
        report = run_lyrics_build(music_dir, cfg=cfg)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    if args.command == "lyrics-import":
        music_dir = args.music_dir or Path(str(cfg["music_dir"]))
        report = import_lyrics_from_library(music_dir, cfg=cfg)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    if args.command == "lyrics-add":
        res = add_lyrics(music_file=args.music, lyrics_file=args.lyrics, cfg=cfg)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("status") == "ok" else 1
    if args.command == "lyrics-report":
        music_dir = args.music_dir or Path(str(cfg["music_dir"]))
        report = run_lyrics_report(music_dir, cfg=cfg)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    if args.command == "idle-diagnose":
        from agents.idle_gate import diagnose_idle

        print(json.dumps(diagnose_idle(), indent=2, ensure_ascii=False))
        return 0
    if args.command == "mv-idle-prefetch":
        import logging

        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
        from agents.mv_idle_prefetch import mv_idle_prefetch_cmd

        report = mv_idle_prefetch_cmd(
            cfg,
            force=bool(args.force),
            dry_run=bool(args.dry_run),
            days=args.days,
            limit=args.limit,
            all_pending=bool(args.all_pending),
            prefetch_asr=not bool(args.no_asr_prefetch),
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report.get("status") in ("ok", "skipped") else 1
    if args.command == "lyrics-asr-prefetch":
        import logging

        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
        report = lyrics_asr_prefetch_cmd(
            cfg,
            music_dir=args.music_dir,
            all_tracks=bool(args.all),
            limit=args.limit,
            days=args.days,
            refresh=bool(args.refresh),
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report.get("status") == "ok" else 1
    if args.command == "review-audit":
        review_dir = args.review_dir or review_queue_root(cfg)
        report = run_review_audit(review_dir)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    if args.command == "package-one":
        res = package_one(
            music_file=args.music,
            cfg=cfg,
            video_path=args.video,
            use_openai=True,
            dry_run=bool(args.dry_run),
            rng=rng,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if args.command == "package-batch":
        res = package_batch(
            music_dir=args.music_dir,
            cfg=cfg,
            use_openai=True,
            dry_run=bool(args.dry_run),
            limit=args.limit,
            rng=rng,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0
    if args.command == "inspire":
        print(json.dumps(
            cmd_inspire(cfg, music=args.music, theme=args.theme, refresh=bool(args.refresh_inspiration), rng=rng),
            indent=2,
            ensure_ascii=False,
        ))
        return 0
    if args.command == "dry-run":
        print(json.dumps(dry_run_one(cfg, music_path=args.music, rng=rng, opts=opts), indent=2, ensure_ascii=False))
        return 0
    if args.command == "dry-run-mix":
        print(json.dumps(dry_run_longform(cfg, duration=args.duration, rng=rng, opts=opts), indent=2, ensure_ascii=False))
        return 0
    if args.command == "dry-run-sleep":
        print(json.dumps(dry_run_longform(cfg, duration=args.duration, rng=rng, opts=opts), indent=2, ensure_ascii=False))
        return 0
    if args.command == "render-mix":
        res = render_longform(cfg, duration=args.duration, persona=args.persona, rng=rng, opts=opts)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("status") == "rendered" else 1
    if args.command == "render-sleep":
        res = render_longform(cfg, duration=args.duration, persona=args.persona, rng=rng, opts=opts)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("status") == "rendered" else 1
    if args.command == "make-thumbnail":
        print(json.dumps(make_thumbnail_cmd(cfg, video=args.video, title=args.title, rng=rng), indent=2, ensure_ascii=False))
        return 0
    if args.command == "render-one":
        res = render_one(cfg, allow_repeat=bool(args.allow_repeat), music_path=args.music, rng=rng, opts=opts)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res.get("status") == "rendered" else 1
    if args.command == "render-batch":
        results = render_batch(
            cfg,
            int(args.count),
            allow_repeat=bool(args.allow_repeat),
            limit=args.limit,
            resume=bool(args.resume),
            fail_fast=bool(args.fail_fast),
            opts=opts,
        )
        print(json.dumps(results, indent=2, ensure_ascii=False))
        ok = sum(1 for r in results if r.get("status") == "rendered")
        blocked = any(r.get("status") == "blocked" for r in results)
        return 0 if ok or blocked else 1
    if args.command == "upload-approved":
        try:
            validate_privacy(args.privacy)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        try:
            report = upload_approved(
                cfg=cfg,
                privacy=args.privacy,
                review_dir=args.review_dir,
                limit=args.limit,
                dry_run=bool(args.dry_run),
                force=bool(args.force),
                fail_fast=bool(args.fail_fast),
            )
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(json.dumps(report, indent=2, ensure_ascii=False))
        if report.get("failed_count", 0) > 0 and not args.dry_run:
            return 1
        return 0
    if args.command == "schedule-approved":
        try:
            report = schedule_approved(
                cfg=cfg,
                daily_limit=int(args.daily_limit or cfg.get("schedule_daily_limit") or 3),
                limit=args.limit,
                times_str=str(args.times or cfg.get("schedule_times") or "08:00,14:00,20:00"),
                timezone_name=str(args.timezone or cfg.get("schedule_timezone") or "America/New_York"),
                start_date=args.start_date,
                privacy_mode=args.privacy,
                review_dir=args.review_dir,
                dry_run=bool(args.dry_run),
                force=bool(args.force),
                fail_fast=bool(args.fail_fast),
            )
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(json.dumps(report, indent=2, ensure_ascii=False))
        if report.get("failed_count", 0) > 0 and not args.dry_run:
            return 1
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
