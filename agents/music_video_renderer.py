"""Render singles, 30m mixes, and 2h sleep videos."""
from __future__ import annotations

import json
import random
import shutil
import subprocess
from pathlib import Path
from typing import Any

from agents.encouragement_subtitles import SubtitleCue, write_dual_layer_ass, write_srt
from agents.inspiration_engine import generate_inspiration, inspiration_to_center_cues
from agents.lyrics_loader import LyricCue, load_lyrics_cues
from agents.mood_matching_engine import CATEGORY_TO_PERSONA, infer_persona, match_for_persona
from agents.music_titles import mix_slug, mix_title, slugify
from agents.quality_check import verify_render
from agents.title_cover_burn import export_thumbnail, title_cue_tuple

VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv", ".avi"}
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"

# 硬性黑名单：任何路径命中以下标记都绝不允许作为素材（私人/非授权内容隔离区）。
# 即使有人误把源目录指向归档盘，这些文件也会被永久排除。
FORBIDDEN_SOURCE_MARKERS = (
    "_old_system_archive",
    "私人别碰",
    "/5278/",
    "5278_",
    "91rb",
    "hboav",
    "grab_5278",
    "manual_videos/5278",
)


def is_forbidden_source(path: Path) -> bool:
    s = str(path).lower()
    return any(marker.lower() in s for marker in FORBIDDEN_SOURCE_MARKERS)

DURATION_TARGETS = {
    "single": None,
    "mix_30m": 30 * 60,
    "sleep_2h": 2 * 60 * 60,
}


def _run(cmd: list[str], *, timeout: int = 7200) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    if r.returncode != 0:
        tail = (r.stderr or r.stdout or "")[-1200:]
        raise RuntimeError(f"ffmpeg failed rc={r.returncode}: {tail}")


def probe_duration(path: Path) -> float:
    r = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        return float((r.stdout or "").strip())
    except ValueError:
        return 0.0


def probe_video_size(path: Path) -> tuple[int, int]:
    r = subprocess.run(
        [FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    parts = (r.stdout or "").strip().split(",")
    if len(parts) >= 2:
        try:
            return int(parts[0]), int(parts[1])
        except ValueError:
            pass
    return 1920, 1080


def _root_only_video_source(root: Path, root_only: set[str]) -> bool:
    try:
        key = str(root.expanduser().resolve())
    except OSError:
        key = str(root.expanduser())
    if key in root_only:
        return True
    return root.name in ("driving", "ferry", "iphone air", "素材2", "mv素材")


def scan_videos(
    sources: list[str | Path],
    *,
    min_duration: float = 3.0,
    root_only: list[str | Path] | None = None,
) -> list[Path]:
    from utils.storage_roots import resolve_media_path

    root_only_keys: set[str] = set()
    for r in (root_only or []):
        p = Path(str(r)).expanduser()
        try:
            root_only_keys.add(str(p.resolve()))
        except OSError:
            root_only_keys.add(str(p))
    out: list[Path] = []
    for root_s in sources:
        root = resolve_media_path(Path(str(root_s)).expanduser())
        if not root.is_dir() or is_forbidden_source(root):
            continue
        flat = _root_only_video_source(root, root_only_keys)
        if flat:
            paths = (p for p in root.iterdir() if p.is_file())
        else:
            paths = (p for p in root.rglob("*") if p.is_file())
        for p in paths:
            if p.name.startswith("._"):
                continue
            if p.suffix.lower() not in VIDEO_EXTS:
                continue
            if is_forbidden_source(p):
                continue
            if probe_duration(p) >= min_duration:
                out.append(p)
    return out


def scan_music(music_dir: str | Path) -> list[Path]:
    from agents.registry import AUDIO_EXTS

    root = Path(str(music_dir)).expanduser()
    if not root.is_dir():
        return []
    out: list[Path] = []
    for p in root.rglob("*"):
        if not p.is_file() or p.name.startswith("._"):
            continue
        if p.suffix.lower() in AUDIO_EXTS:
            out.append(p)
    return sorted(out)


def scan_music_for_persona(music_dir: str | Path, persona: str) -> list[Path]:
    all_music = scan_music(music_dir)
    cat = next((k for k, v in CATEGORY_TO_PERSONA.items() if v == persona), None)
    if not cat:
        return all_music
    return [m for m in all_music if cat in str(m).lower()] or all_music


def _scale_filter(cfg: dict[str, Any]) -> str:
    w = int(cfg.get("output_width") or 1920)
    h = int(cfg.get("output_height") or 1080)
    max_w = int(cfg.get("max_output_width") or 3840)
    return (
        f"scale='min(iw,{max_w})':'min(ih,{max_w})':force_original_aspect_ratio=decrease:flags=lanczos,"
        f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1"
    )


def pick_footage_pool(
    videos: list[Path],
    target_duration: float,
    *,
    rng: random.Random,
    real_ratio: float = 0.7,
) -> list[Path]:
    del real_ratio
    if not videos:
        return []
    r = list(videos)
    rng.shuffle(r)
    picked: list[Path] = []
    total = 0.0
    idx = 0
    while total < target_duration + 2.0 and idx < len(r) * 8:
        v = r[idx % len(r)]
        picked.append(v)
        total += probe_duration(v)
        idx += 1
        if len(picked) >= 24:
            break
    return picked


def _build_concat_file(segments: list[Path], list_path: Path) -> None:
    lines = []
    for p in segments:
        esc = str(p).replace("'", "'\\''")
        lines.append(f"file '{esc}'")
    list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _transcode_segment(src: Path, dest: Path, cfg: dict[str, Any]) -> Path:
    vf = _scale_filter(cfg)
    _run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-err_detect", "ignore_err",
        "-i", str(src),
        "-vf", vf,
        "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-pix_fmt", "yuv420p",
        str(dest),
    ])
    return dest


def render_background(
    footage: list[Path],
    duration: float,
    work_dir: Path,
    cfg: dict[str, Any],
) -> Path:
    from utils.storage_roots import resolve_media_path

    footage = [resolve_media_path(p) for p in footage]
    work_dir.mkdir(parents=True, exist_ok=True)
    vf = _scale_filter(cfg)
    if len(footage) == 1:
        src = footage[0]
        out = work_dir / "bg.mp4"
        _run([
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-err_detect", "ignore_err",
            "-stream_loop", "-1", "-i", str(src),
            "-t", f"{duration:.3f}",
            "-vf", vf,
            "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
            "-pix_fmt", "yuv420p",
            str(out),
        ])
        return out

    proxies: list[Path] = []
    for i, src in enumerate(footage):
        proxy = work_dir / f"seg_{i:03d}.mp4"
        try:
            if not proxy.is_file() or proxy.stat().st_size < 50_000:
                _transcode_segment(src, proxy, cfg)
            if proxy.is_file() and proxy.stat().st_size >= 50_000:
                proxies.append(proxy)
        except RuntimeError:
            continue
    if not proxies:
        raise RuntimeError("no usable footage segments after transcode")
    if len(proxies) == 1:
        out = work_dir / "bg.mp4"
        _run([
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-stream_loop", "-1", "-i", str(proxies[0]),
            "-t", f"{duration:.3f}",
            "-c:v", "copy",
            "-an",
            str(out),
        ])
        return out

    concat_list = work_dir / "concat.txt"
    _build_concat_file(proxies, concat_list)
    raw = work_dir / "bg_raw.mp4"
    _run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-fflags", "+genpts+discardcorrupt",
        "-f", "concat", "-safe", "0", "-i", str(concat_list),
        "-vf", vf,
        "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
        "-pix_fmt", "yuv420p",
        str(raw),
    ])
    out = work_dir / "bg.mp4"
    _run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-stream_loop", "-1", "-i", str(raw),
        "-t", f"{duration:.3f}",
        "-c:v", "copy",
        str(out),
    ])
    return out


def mux_music(bg_video: Path, music_file: Path, out_path: Path, cfg: dict[str, Any]) -> Path:
    vol = float(cfg.get("music_volume") or 1.0)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    _run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(bg_video),
        "-i", str(music_file),
        "-filter_complex", f"[1:a]volume={vol},alimiter=limit=0.98[aout]",
        "-map", "0:v:0", "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        str(out_path),
    ])
    return out_path


def burn_subtitles(video_in: Path, ass_path: Path, video_out: Path) -> Path:
    esc = str(ass_path).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    _run([
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(video_in),
        "-vf", f"ass={esc}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "copy",
        "-movflags", "+faststart",
        str(video_out),
    ])
    return video_out


def concat_music_with_crossfade(
    tracks: list[Path],
    out_path: Path,
    *,
    crossfade_sec: float = 2.0,
    target_duration: float | None = None,
    loop_to_fill: bool = False,
) -> tuple[Path, float]:
    """Chain tracks with acrossfade; optionally loop to fill target duration."""
    if not tracks:
        raise RuntimeError("no tracks for audio mix")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cf = max(0.5, float(crossfade_sec))

    sequence = list(tracks)
    if loop_to_fill and target_duration:
        total = sum(max(0.0, probe_duration(t) - cf) for t in sequence) + probe_duration(sequence[-1])
        guard = 0
        while total < target_duration and guard < 200:
            sequence.extend(tracks)
            total = sum(max(0.0, probe_duration(t) - cf) for t in sequence) + probe_duration(sequence[-1])
            guard += 1

    if len(sequence) == 1:
        dur = probe_duration(sequence[0])
        if target_duration and dur > target_duration + 1:
            _run([
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(sequence[0]),
                "-t", f"{target_duration:.3f}",
                "-c:a", "aac", "-b:a", "192k",
                str(out_path),
            ])
            return out_path, target_duration
        shutil.copy2(sequence[0], out_path)
        return out_path, dur

    inputs: list[str] = []
    for t in sequence:
        inputs.extend(["-i", str(t)])

    n = len(sequence)
    parts: list[str] = []
    prev = "[0:a]"
    for i in range(1, n):
        nxt = f"[{i}:a]"
        out_label = f"[a{i}]" if i < n - 1 else "[aout]"
        parts.append(f"{prev}{nxt}acrossfade=d={cf}:c1=tri:c2=tri{out_label}")
        prev = out_label

    fc = ";".join(parts)
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *inputs, "-filter_complex", fc, "-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    if target_duration:
        cmd.extend(["-t", f"{target_duration:.3f}"])
    cmd.append(str(out_path))
    _run(cmd, timeout=7200)
    return out_path, probe_duration(out_path)


def select_tracks_for_target(
    candidates: list[Path],
    *,
    target_duration: float,
    min_count: int,
    max_count: int,
    crossfade_sec: float,
    rng: random.Random,
    allow_repeat_within: bool = False,
) -> list[Path]:
    pool = list(candidates)
    rng.shuffle(pool)
    picked: list[Path] = []
    total = 0.0
    idx = 0
    while len(picked) < max_count and idx < len(pool) * 6:
        track = pool[idx % len(pool)]
        if not allow_repeat_within and track in picked:
            idx += 1
            continue
        d = probe_duration(track)
        if d < 10.0:
            idx += 1
            continue
        picked.append(track)
        total += max(0.0, d - crossfade_sec)
        idx += 1
        if len(picked) >= min_count and total >= target_duration * 0.92:
            break
    if len(picked) < min_count and pool:
        while len(picked) < min_count:
            picked.append(pool[len(picked) % len(pool)])
    return picked


def _output_dir_for_mode(cfg: dict[str, Any], duration_mode: str) -> Path:
    if duration_mode == "mix_30m":
        return Path(str(cfg.get("mix_output_dir") or Path(str(cfg["output_dir"])) / "mixes"))
    if duration_mode == "sleep_2h":
        return Path(str(cfg.get("sleep_output_dir") or Path(str(cfg["output_dir"])) / "sleep"))
    return Path(str(cfg["output_dir"]))


def _subtitle_mode(duration_mode: str) -> str:
    if duration_mode == "mix_30m":
        return "mix_30m"
    if duration_mode == "sleep_2h":
        return "sleep_2h"
    return "single"


def _lyric_cues_to_subtitle(cues: list[LyricCue]) -> list[SubtitleCue]:
    return [SubtitleCue(start=c.start, end=c.end, text=c.text.replace("\n", "\\N")) for c in cues]


def prepare_subtitle_layers(
    *,
    music_file: Path,
    duration: float,
    duration_mode: str,
    cfg: dict[str, Any],
    persona: str,
    material_tags: list[str] | None = None,
    use_inspiration: bool = False,
    refresh_inspiration: bool = False,
    inspiration_theme: str | None = None,
    lyrics_path: Path | None = None,
    lyrics_mode: str = "auto",
    rng: random.Random | None = None,
) -> dict[str, Any]:
    """Build lyrics (bottom) + inspiration (center) layers."""
    no_lyrics = lyrics_mode == "none"
    explicit_lyrics = lyrics_path if lyrics_mode not in ("auto", "none") else None
    lyric_cues, lyrics_meta = load_lyrics_cues(
        music_file,
        lyrics_path=explicit_lyrics or (None if lyrics_mode == "auto" else lyrics_path),
        duration=duration,
        no_lyrics=no_lyrics,
        cfg=cfg,
        refresh_asr=bool(cfg.get("lyrics_asr_refresh")),
    )
    lyrics_subs = _lyric_cues_to_subtitle(lyric_cues)

    inspiration_payload: dict[str, Any] | None = None
    inspiration_subs: list[SubtitleCue] = []
    insp_enabled = use_inspiration or bool(cfg.get("inspiration_enabled"))
    if insp_enabled:
        use_openai = bool(use_inspiration) and bool(cfg.get("inspiration_use_openai", True))
        inspiration_payload = generate_inspiration(
            music_file=music_file,
            persona=persona,
            duration_mode=duration_mode,
            material_tags=material_tags or [],
            mood_tags=[persona],
            video_duration=duration,
            theme=inspiration_theme,
            cfg=cfg,
            refresh=refresh_inspiration,
            use_openai=use_openai,
        )
        title_skip = float(cfg.get("title_burn_duration_sec") or 10) + 1.0
        inspiration_subs = inspiration_to_center_cues(
            inspiration_payload,
            duration,
            duration_mode=duration_mode,
            title_skip=title_skip,
        )

    subtitle_layers: list[str] = []
    if lyrics_subs:
        subtitle_layers.append("lyrics_bottom")
    if inspiration_subs:
        subtitle_layers.append("inspiration_center")

    return {
        "lyrics_cues": lyrics_subs,
        "inspiration_cues": inspiration_subs,
        "lyrics_meta": lyrics_meta,
        "inspiration_payload": inspiration_payload,
        "subtitle_layers": subtitle_layers,
        "inspiration_layer_enabled": bool(inspiration_subs),
    }


def render_music_video(
    *,
    music_file: Path,
    footage: list[Path],
    song_title: str,
    cfg: dict[str, Any],
    output_path: Path | None = None,
    work_dir: Path | None = None,
    rng: random.Random | None = None,
    duration_mode: str = "single",
    persona: str | None = None,
    use_inspiration: bool = False,
    refresh_inspiration: bool = False,
    inspiration_theme: str | None = None,
    lyrics_mode: str = "auto",
    lyrics_path: Path | None = None,
    material_tags: list[str] | None = None,
) -> dict[str, Any]:
    r = rng or random.Random()
    music_file = music_file.expanduser().resolve()
    duration = probe_duration(music_file)
    if duration < 10.0:
        raise RuntimeError(f"music too short: {music_file} ({duration}s)")

    cache = Path(str(cfg["cache_dir"]))
    work = work_dir or (cache / "work" / slugify(song_title))
    work.mkdir(parents=True, exist_ok=True)

    out_dir = _output_dir_for_mode(cfg, duration_mode)
    out_dir.mkdir(parents=True, exist_ok=True)
    final = output_path or (out_dir / f"{slugify(song_title)}.mp4")

    if not footage:
        raise RuntimeError("no footage provided")

    pool = pick_footage_pool(footage, duration, rng=r)
    bg = render_background(pool, duration, work, cfg)
    composed = work / "composed.mp4"
    mux_music(bg, music_file, composed, cfg)

    sub_layers = prepare_subtitle_layers(
        music_file=music_file,
        duration=duration,
        duration_mode=duration_mode,
        cfg=cfg,
        persona=persona or infer_persona(music_file),
        material_tags=material_tags,
        use_inspiration=use_inspiration,
        refresh_inspiration=refresh_inspiration,
        inspiration_theme=inspiration_theme,
        lyrics_path=lyrics_path,
        lyrics_mode=lyrics_mode,
        rng=r,
    )
    lyrics_cues = sub_layers["lyrics_cues"]
    inspiration_cues = sub_layers["inspiration_cues"]
    inspiration_payload = sub_layers.get("inspiration_payload")
    lyrics_meta = sub_layers.get("lyrics_meta") or {}

    srt_path = work / "lyrics.srt"
    ass_path = work / "dual_layer.ass"
    write_srt(lyrics_cues, srt_path)

    thumb_sub = None
    if inspiration_payload:
        thumb_sub = str(inspiration_payload.get("thumbnail_subtitle") or "").replace("\\N", " ")

    title_tuple = None
    title_sub = str(cfg.get("title_burn_subtitle") or "").strip() or None
    if cfg.get("title_burn_enabled", True):
        opening_insp = None
        if inspiration_payload:
            opening_insp = str(inspiration_payload.get("opening_text") or "").strip()
        title_tuple = title_cue_tuple(
            song_title,
            cfg,
            rng=r,
            thumbnail_subtitle=thumb_sub,
            opening_inspiration=opening_insp,
            subtitle=title_sub,
        )

    has_subs = bool(lyrics_cues or inspiration_cues or title_tuple)
    subs_on = cfg.get("subtitle_burn_enabled", True)
    title_on = cfg.get("title_burn_enabled", True)
    need_burn = (subs_on and (lyrics_cues or inspiration_cues)) or (title_on and title_tuple)
    if need_burn and has_subs:
        write_dual_layer_ass(
            ass_path,
            lyrics_cues=lyrics_cues if subs_on else [],
            inspiration_cues=inspiration_cues if subs_on else [],
            title_cue=title_tuple if title_on else None,
            lyrics_font_size=int(cfg.get("subtitle_font_size") or 42),
            inspiration_font_size=int(cfg.get("inspiration_font_size") or 64),
            title_font_size=int(cfg.get("title_font_size") or 82),
            sleep_mode=duration_mode == "sleep_2h",
        )
        burn_subtitles(composed, ass_path, final)
    else:
        shutil.copy2(composed, final)

    thumb = None
    try:
        thumb = export_thumbnail(
            video_path=final,
            title=song_title,
            cfg=cfg,
            rng=r,
            subtitle=title_sub or thumb_sub,
        )
    except Exception:
        thumb = None

    qc = verify_render(final, target_duration_sec=duration)
    meta = {
        "music_file": str(music_file),
        "output_file": str(final),
        "song_title": song_title,
        "duration": round(duration, 3),
        "total_duration": round(duration, 3),
        "source_videos": [str(p) for p in pool],
        "lyrics_line_count": lyrics_meta.get("lyrics_line_count", 0),
        "inspiration_cue_count": len(inspiration_cues),
        "work_dir": str(work),
        "srt_path": str(srt_path),
        "ass_path": str(ass_path),
        "duration_mode": duration_mode,
        "persona": persona or infer_persona(music_file),
        "output_thumbnail": str(thumb) if thumb else None,
        "quality_check": qc,
        "content_type": "single",
        "lyrics_meta": lyrics_meta,
        "inspiration_payload": inspiration_payload,
        "subtitle_layers": sub_layers.get("subtitle_layers") or [],
        "inspiration_layer_enabled": sub_layers.get("inspiration_layer_enabled", False),
    }
    (work / "render_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta


def render_longform_video(
    *,
    cfg: dict[str, Any],
    duration_mode: str,
    persona: str | None = None,
    rng: random.Random | None = None,
    dry_run: bool = False,
    use_inspiration: bool = False,
    refresh_inspiration: bool = False,
    inspiration_theme: str | None = None,
    lyrics_mode: str = "auto",
    lyrics_path: Path | None = None,
) -> dict[str, Any]:
    r = rng or random.Random()
    target = float(DURATION_TARGETS[duration_mode] or 0)
    if target <= 0:
        raise RuntimeError(f"invalid duration_mode: {duration_mode}")

    chosen_persona = persona or r.choice(list(CATEGORY_TO_PERSONA.values()))
    title = mix_title(duration_label="2h" if duration_mode == "sleep_2h" else "30m", rng=r)
    crossfade = float(cfg.get("crossfade_sec") or 2.0)

    if duration_mode == "mix_30m":
        min_tracks, max_tracks = 8, 12
        content_type = "mix_30m"
    else:
        min_tracks, max_tracks = 20, 35
        content_type = "sleep_2h"

    candidates = scan_music_for_persona(cfg["music_dir"], chosen_persona)
    if not candidates:
        candidates = scan_music(cfg["music_dir"])
    if not candidates:
        return {"status": "blocked", "reason": "no_music_files"}

    tracks = select_tracks_for_target(
        candidates,
        target_duration=target,
        min_count=min_tracks,
        max_count=max_tracks,
        crossfade_sec=crossfade,
        rng=r,
        allow_repeat_within=duration_mode == "sleep_2h",
    )

    match = match_for_persona(chosen_persona, cfg, target_duration=target, rng=r)
    footage = [Path(p) for p in match.get("selected_paths") or []]
    if not footage:
        footage = scan_videos(cfg.get("video_sources") or [], root_only=cfg.get("video_sources_root_only") or [])
    if not footage:
        return {"status": "blocked", "reason": "no_video_sources"}

    est_audio = sum(probe_duration(t) for t in tracks)
    result: dict[str, Any] = {
        "status": "dry_run" if dry_run else "pending",
        "content_type": content_type,
        "duration_mode": duration_mode,
        "persona": chosen_persona,
        "title": title,
        "target_duration_sec": target,
        "selected_music_files": [str(t) for t in tracks],
        "track_count": len(tracks),
        "estimated_audio_sec": round(est_audio, 1),
        "selected_materials": match.get("selected_materials") or [],
        "selected_paths": match.get("selected_paths") or [],
        "match_reasons": [m.get("match_reason") for m in (match.get("selected_materials") or [])[:5]],
        "output_file": str(_output_dir_for_mode(cfg, duration_mode) / f"{mix_slug(title)}.mp4"),
    }
    if dry_run:
        result["subtitle_mode"] = _subtitle_mode(duration_mode)
        anchor = tracks[0] if tracks else None
        if anchor:
            sub_layers = prepare_subtitle_layers(
                music_file=anchor,
                duration=target,
                duration_mode=duration_mode,
                cfg=cfg,
                persona=chosen_persona,
                material_tags=[t for m in (match.get("selected_materials") or []) for t in (m.get("tags") or [])],
                use_inspiration=use_inspiration,
                refresh_inspiration=False,
                inspiration_theme=inspiration_theme,
                lyrics_mode=lyrics_mode,
                lyrics_path=lyrics_path,
                rng=r,
            )
            result["lyrics_meta"] = sub_layers.get("lyrics_meta")
            result["subtitle_layers"] = sub_layers.get("subtitle_layers")
            result["inspiration_preview"] = {
                "theme": (sub_layers.get("inspiration_payload") or {}).get("theme"),
                "opening_text": (sub_layers.get("inspiration_payload") or {}).get("opening_text"),
                "inspiration_cue_count": len(sub_layers.get("inspiration_cues") or []),
            }
        return result

    cache = Path(str(cfg["cache_dir"]))
    work = cache / "work" / mix_slug(title)
    work.mkdir(parents=True, exist_ok=True)
    out_dir = _output_dir_for_mode(cfg, duration_mode)
    out_dir.mkdir(parents=True, exist_ok=True)
    final = out_dir / f"{mix_slug(title)}.mp4"

    audio_mix = work / "audio_mix.m4a"
    concat_music_with_crossfade(
        tracks,
        audio_mix,
        crossfade_sec=crossfade,
        target_duration=target,
        loop_to_fill=True,
    )
    audio_dur = probe_duration(audio_mix)
    render_dur = max(audio_dur, target * 0.98)

    pool = pick_footage_pool(footage, render_dur, rng=r)
    bg = render_background(pool, render_dur, work, cfg)
    composed = work / "composed.mp4"
    mux_music(bg, audio_mix, composed, cfg)

    anchor = tracks[0]
    mat_tags = [t for m in (match.get("selected_materials") or []) for t in (m.get("tags") or [])]
    sub_layers = prepare_subtitle_layers(
        music_file=anchor,
        duration=render_dur,
        duration_mode=duration_mode,
        cfg=cfg,
        persona=chosen_persona,
        material_tags=mat_tags,
        use_inspiration=use_inspiration,
        refresh_inspiration=refresh_inspiration,
        inspiration_theme=inspiration_theme,
        lyrics_mode=lyrics_mode,
        lyrics_path=lyrics_path,
        rng=r,
    )
    inspiration_payload = sub_layers.get("inspiration_payload")
    thumb_sub = str((inspiration_payload or {}).get("thumbnail_subtitle") or "").replace("\\N", " ") or None
    ass_path = work / "dual_layer.ass"
    opening_insp = str((inspiration_payload or {}).get("opening_text") or "").strip() or None
    title_tuple = (
        title_cue_tuple(
            title,
            cfg,
            rng=r,
            thumbnail_subtitle=thumb_sub,
            opening_inspiration=opening_insp,
        )
        if cfg.get("title_burn_enabled", True)
        else None
    )
    write_dual_layer_ass(
        ass_path,
        lyrics_cues=sub_layers["lyrics_cues"],
        inspiration_cues=sub_layers["inspiration_cues"],
        title_cue=title_tuple,
        lyrics_font_size=int(cfg.get("subtitle_font_size") or 42),
        inspiration_font_size=int(cfg.get("inspiration_font_size") or 64),
        title_font_size=int(cfg.get("title_font_size") or 82),
        sleep_mode=duration_mode == "sleep_2h",
    )
    burn_subtitles(composed, ass_path, final)

    thumb = None
    try:
        thumb = export_thumbnail(video_path=final, title=title, cfg=cfg, rng=r, subtitle=thumb_sub)
    except Exception:
        pass

    qc = verify_render(final, target_duration_sec=target if duration_mode == "mix_30m" else render_dur)
    result.update({
        "status": "rendered" if qc.get("ok") else "failed",
        "output_file": str(final),
        "duration": round(render_dur, 3),
        "total_duration": round(render_dur, 3),
        "output_thumbnail": str(thumb) if thumb else None,
        "quality_check": qc,
        "source_videos": [str(p) for p in pool],
        "work_dir": str(work),
        "lyrics_meta": sub_layers.get("lyrics_meta"),
        "inspiration_payload": inspiration_payload,
        "subtitle_layers": sub_layers.get("subtitle_layers") or [],
        "inspiration_cue_count": len(sub_layers.get("inspiration_cues") or []),
    })
    (work / "render_meta.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    return result
