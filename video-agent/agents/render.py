"""FFmpeg render agent — concat segments, music bed, title burn."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from agents import clip_selector, db, music, registry, title_burn
from agents.common import (
    ffmpeg_bin,
    get_config,
    get_logger,
    log_error,
    render_settings,
    resolve_path,
    run_ffmpeg,
    safe_stem,
)
from agents.source_hash import compute_source_hash

OUTPUT_TYPE_LONG_MUSIC = "long_music"
OUTPUT_TYPE_SHORTS = "shorts"
OUTPUT_TYPE_LONG = "long"


def output_path_for(path: Path, variant: str, *, force: bool = False) -> Path:
    """Resolve output path; never overwrite existing files unless force uses timestamp suffix."""
    base = resolve_path("output_long_dir") if variant == "long" else resolve_path("output_shorts_dir")
    base.mkdir(parents=True, exist_ok=True)
    default = base / f"{safe_stem(path)}_{variant}.mp4"
    if default.exists() and force:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        return base / f"{safe_stem(path)}_{variant}_{ts}.mp4"
    return default


def cache_render_dir() -> Path:
    d = resolve_path("cache_dir") / "render_intermediate"
    d.mkdir(parents=True, exist_ok=True)
    return d


def trimmed_video_path(path: Path) -> Path:
    return cache_render_dir() / f"{safe_stem(path)}_trimmed.mp4"


def with_music_video_path(path: Path) -> Path:
    return cache_render_dir() / f"{safe_stem(path)}_with_music.mp4"


def _output_type_for_variant(variant: str, *, with_music: bool = False) -> str:
    if variant == "shorts":
        return OUTPUT_TYPE_SHORTS
    return OUTPUT_TYPE_LONG_MUSIC if with_music else OUTPUT_TYPE_LONG


def _check_skip(
    path: Path,
    output_type: str,
    variant: str,
    *,
    force: bool = False,
) -> Path | None:
    """Return existing output path if render should be skipped."""
    log = get_logger("video-agent.render")
    if force:
        return None
    if registry.should_skip(path, output_type, force=False):
        row = registry.get_latest_success(compute_source_hash(path), output_type)
        if row and row.get("output_path"):
            out = Path(row["output_path"])
            log.info("registry skip: %s → %s", path.name, out.name)
            return out
    default = output_path_for(path, variant, force=False)
    if default.exists() and default.stat().st_size > 0:
        log.info("output exists, skip (no overwrite): %s", default.name)
        return default
    return None


def _has_audio(path: Path) -> bool:
    row = db.get_media(str(path))
    if row and row.get("audio_codec"):
        return True
    from agents.analyze import probe_video
    meta = probe_video(path)
    return bool(meta and meta.get("audio_codec"))


def _build_concat_filter(segments: list[dict], *, with_audio: bool) -> tuple[str, list[str]]:
    parts: list[str] = []
    concat_in: list[str] = []
    for i, seg in enumerate(segments):
        start = float(seg["start_sec"])
        end = float(seg["end_sec"])
        parts.append(f"[0:v]trim=start={start}:end={end},setpts=PTS-STARTPTS[v{i}]")
        if with_audio:
            parts.append(f"[0:a]atrim=start={start}:end={end},asetpts=PTS-STARTPTS[a{i}]")
            concat_in.append(f"[v{i}][a{i}]")
        else:
            concat_in.append(f"[v{i}]")
    n = len(segments)
    if with_audio:
        fc = ";".join(parts) + ";" + "".join(concat_in) + f"concat=n={n}:v=1:a=1[outv][outa]"
        return fc, ["-map", "[outv]", "-map", "[outa]"]
    fc = ";".join(parts) + ";" + "".join(concat_in) + f"concat=n={n}:v=1:a=0[outv]"
    return fc, ["-map", "[outv]"]


def segment_duration(segments: list[dict]) -> float:
    return sum(float(s["end_sec"]) - float(s["start_sec"]) for s in segments)


def render_segments(
    path: Path,
    segments: list[dict],
    out_path: Path,
    *,
    strip_audio: bool = False,
    skip_if_exists: bool = True,
) -> bool:
    """Render selected segments; never overwrite source input."""
    log = get_logger("video-agent.render")
    if out_path.resolve() == path.resolve():
        log.error("refusing to overwrite source: %s", path)
        return False
    if skip_if_exists and out_path.exists() and out_path.stat().st_size > 0:
        log.info("intermediate exists, skipping: %s", out_path.name)
        return True

    cfg = render_settings()
    ff = ffmpeg_bin()
    vcodec = cfg.get("video_codec") or "libx264"
    acodec = cfg.get("audio_codec") or "aac"
    crf = str(cfg.get("crf") or 18)
    preset = cfg.get("preset") or "slow"
    abr = cfg.get("audio_bitrate") or "192k"
    pix = cfg.get("pix_fmt") or "yuv420p"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with_audio = _has_audio(path) and not strip_audio

    if len(segments) == 1:
        start = float(segments[0]["start_sec"])
        end = float(segments[0]["end_sec"])
        cmd = [
            ff, "-y", "-ss", str(start), "-i", str(path),
            "-t", str(end - start),
            "-c:v", vcodec, "-preset", preset, "-crf", crf,
            "-pix_fmt", pix,
        ]
        if with_audio:
            cmd.extend(["-c:a", acodec, "-b:a", abr])
        else:
            cmd.append("-an")
        cmd.append(str(out_path))
    else:
        fc, maps = _build_concat_filter(segments, with_audio=with_audio)
        cmd = [
            ff, "-y", "-i", str(path),
            "-filter_complex", fc,
            *maps,
            "-c:v", vcodec, "-preset", preset, "-crf", crf,
            "-pix_fmt", pix,
        ]
        if with_audio:
            cmd.extend(["-c:a", acodec, "-b:a", abr])
        cmd.append(str(out_path))

    try:
        proc = run_ffmpeg(cmd, timeout=7200)
        if proc.returncode != 0:
            log.warning("ffmpeg render failed: %s", (proc.stderr or "")[-800:])
            return False
        log.info("rendered segments → %s", out_path.name)
        return out_path.exists() and out_path.stat().st_size > 0
    except Exception as exc:
        log_error(f"render.render_segments({path})", exc)
        return False


def mux_video_with_music_bed(video_path: Path, music_bed: Path, out_path: Path) -> bool:
    log = get_logger("video-agent.render")
    cfg = render_settings()
    ff = ffmpeg_bin()
    abr = (get_config().get("music") or {}).get("audio_bitrate") or cfg.get("audio_bitrate") or "192k"
    acodec = cfg.get("audio_codec") or "aac"
    vcodec = cfg.get("video_codec") or "libx264"
    preset = cfg.get("preset") or "slow"
    crf = str(cfg.get("crf") or 18)
    pix = cfg.get("pix_fmt") or "yuv420p"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        ff, "-y",
        "-i", str(video_path),
        "-i", str(music_bed),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", vcodec, "-preset", preset, "-crf", crf,
        "-pix_fmt", pix,
        "-c:a", acodec, "-b:a", abr,
        "-shortest",
        str(out_path),
    ]
    try:
        proc = run_ffmpeg(cmd, timeout=7200)
        if proc.returncode != 0:
            log.error("mux music failed: %s", (proc.stderr or "")[-800:])
            return False
        log.info("muxed music bed → %s", out_path.name)
        return out_path.exists() and out_path.stat().st_size > 0
    except Exception as exc:
        log_error(f"render.mux_video_with_music_bed({video_path})", exc)
        return False


def _resolve_long_plan(path: Path) -> dict | None:
    plan = clip_selector.load_clip_plan(path, "long")
    if plan:
        return plan
    row = db.get_media(str(path))
    if not row:
        return None
    orientation = row.get("orientation") or "landscape"
    duration = float(row.get("duration") or 0)
    plan = clip_selector.select_clips(path, orientation=orientation, duration=duration)
    if plan and plan.get("variant") == "long":
        return plan
    if orientation != "portrait":
        plan = clip_selector.build_clip_plan(path, orientation, duration)
        clip_selector.save_clip_plan(path, plan)
        return plan
    return None


def render_long_with_music(
    path: Path,
    *,
    force: bool = False,
    title: str | None = None,
    source_hash: str | None = None,
) -> Path | None:
    log = get_logger("video-agent.render")
    music_cfg = get_config().get("music") or {}
    output_type = OUTPUT_TYPE_LONG_MUSIC

    skipped = _check_skip(path, output_type, "long", force=force)
    if skipped:
        return skipped

    if not music_cfg.get("enabled", True):
        log.warning("music disabled; falling back to basic long render")
        return render_variant(path, "long", force=force, source_hash=source_hash)

    plan = _resolve_long_plan(path)
    if not plan:
        log.info("skip long-music for %s (no plan)", path.name)
        return None

    segments = plan["segments"]
    duration = segment_duration(segments)
    final_out = output_path_for(path, "long", force=force)
    sh = source_hash or compute_source_hash(path)
    skip_intermediate = not force

    trimmed = trimmed_video_path(path)
    strip = bool(music_cfg.get("remove_original_audio", True))
    if not render_segments(path, segments, trimmed, strip_audio=strip, skip_if_exists=skip_intermediate):
        registry.record_failure(path, output_type, "trim failed", source_hash=sh)
        db.update_media(str(path), status="render_failed", error_message="trim failed")
        return None

    bed = music.build_music_bed(path, duration)
    if not bed:
        registry.record_failure(path, output_type, "music bed failed", source_hash=sh)
        db.update_media(str(path), status="render_failed", error_message="music bed failed")
        return None

    with_music = with_music_video_path(path)
    if not mux_video_with_music_bed(trimmed, bed, with_music):
        registry.record_failure(path, output_type, "music mux failed", source_hash=sh)
        db.update_media(str(path), status="render_failed", error_message="music mux failed")
        return None

    if not title_burn.apply_title_burn(with_music, final_out, title=title):
        registry.record_failure(path, output_type, "title burn failed", source_hash=sh)
        db.update_media(str(path), status="render_failed", error_message="title burn failed")
        return None

    registry.record_success(path, final_out, output_type, source_hash=sh)
    db.update_media(str(path), output_path=str(final_out), status="rendered")
    log.info("long-music complete → %s", final_out.name)
    return final_out


def render_long_music_all(*, force: bool = False) -> int:
    log = get_logger("video-agent.render")
    registry.init_registry()
    rows = db.list_media()
    n = 0
    for row in rows:
        path = Path(row["file_path"])
        if not path.exists():
            continue
        if (row.get("orientation") or "landscape") == "portrait":
            continue
        if render_long_with_music(path, force=force):
            n += 1
    log.info("rendered %d long video(s) with music+title", n)
    return n


def render_variant(
    path: Path,
    variant: str,
    *,
    force: bool = False,
    source_hash: str | None = None,
) -> Path | None:
    log = get_logger("video-agent.render")
    output_type = _output_type_for_variant(variant)

    skipped = _check_skip(path, output_type, variant, force=force)
    if skipped:
        return skipped

    plan = clip_selector.load_clip_plan(path, variant)
    if not plan:
        row = db.get_media(str(path))
        if not row:
            log.warning("no media row for %s", path)
            return None
        orientation = row.get("orientation") or "landscape"
        duration = float(row.get("duration") or 0)
        plan = clip_selector.select_clips(path, orientation=orientation, duration=duration)
        if not plan or plan.get("variant") != variant:
            if variant == "long" and orientation != "portrait":
                plan = clip_selector.build_clip_plan(path, orientation, duration)
                clip_selector.save_clip_plan(path, plan)
            elif variant == "shorts" and orientation == "portrait":
                plan = clip_selector.build_clip_plan(path, orientation, duration)
                clip_selector.save_clip_plan(path, plan)
            else:
                log.info("skip %s for %s (orientation=%s)", variant, path.name, orientation)
                return None

    if not plan or plan.get("variant") != variant:
        return None

    out = output_path_for(path, variant, force=force)
    sh = source_hash or compute_source_hash(path)

    ok = render_segments(path, plan["segments"], out, strip_audio=False, skip_if_exists=False)
    if ok:
        registry.record_success(path, out, output_type, source_hash=sh)
        db.update_media(str(path), output_path=str(out), status="rendered")
        return out
    registry.record_failure(path, output_type, f"render {variant} failed", source_hash=sh)
    db.update_media(str(path), status="render_failed", error_message=f"render {variant} failed")
    return None


def render_long_all(*, force: bool = False) -> int:
    log = get_logger("video-agent.render")
    registry.init_registry()
    rows = db.list_media()
    n = 0
    for row in rows:
        path = Path(row["file_path"])
        if not path.exists():
            continue
        if (row.get("orientation") or "landscape") == "portrait":
            continue
        if render_variant(path, "long", force=force):
            n += 1
    log.info("rendered %d long video(s)", n)
    return n


def render_shorts_all(*, force: bool = False) -> int:
    log = get_logger("video-agent.render")
    registry.init_registry()
    rows = db.list_media()
    n = 0
    for row in rows:
        path = Path(row["file_path"])
        if not path.exists():
            continue
        if (row.get("orientation") or "landscape") != "portrait":
            continue
        if render_variant(path, "shorts", force=force):
            n += 1
    log.info("rendered %d short(s)", n)
    return n
