"""Long-form (12-15 min) pipeline: sectioned script -> per-section TTS ->
multi-shot Ken Burns render with intro/outro -> chapters + SEO description."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import render as rnd
from . import sources, tts
from .config import deliverables_dir, load_config, slugify, work_dir
from .script import generate_longform_script


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _fmt_ts(sec: float) -> str:
    s = int(round(sec))
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def _build_image_pool(script: dict[str, Any], src: sources.ArtworkSource, wdir: Path, cfg: dict[str, Any]) -> list[Path]:
    pool: list[Path] = []
    if src.image_path:
        pool.append(Path(src.image_path))
    want = int(cfg.get("longform_image_pool", 6))
    long_edge = int(cfg.get("image_target_long_edge", 2400))
    # query the artwork itself (not the artist) so pool shots stay on-topic
    query = str(script.get("artwork_en") or script.get("input_name") or script.get("met_query") or "")
    if want > 1 and query:
        items = sources.commons_image_pool(query, limit=want + 2)
        idx = 0
        for it in items:
            if len(pool) >= want:
                break
            dest = wdir / "image" / f"pool_{idx:02d}.jpg"
            idx += 1
            got = sources.download_url(it["url"], dest, long_edge=long_edge)
            if got and got not in pool:
                pool.append(got)
    return pool or ([Path(src.image_path)] if src.image_path else [])


def _build_description(script: dict[str, Any], src: sources.ArtworkSource, chapters: list[tuple[float, str]]) -> str:
    # display metadata is script-driven (the image source may be a reproduction)
    name = str(script.get("input_name") or script.get("artwork_en") or "")
    artist = str(script.get("artist") or "")
    year = str(script.get("year") or "")
    museum = str(script.get("museum") or "")
    head = "，".join(x for x in (name, artist, year) if x)
    if museum:
        head += f"，现藏于{museum}"
    head += "。"
    hook = str(script.get("hook") or script.get("description") or "").strip()
    highlights = [str(x) for x in (script.get("highlights") or [])][:4]
    hl = "\n".join(f"• {h}" for h in highlights)
    chap = "\n".join(f"{_fmt_ts(t)} {title}" for t, title in chapters)
    tags = script.get("tags") or []
    tag_line = " ".join(f"#{str(t).replace(' ', '')}" for t in (["名作背后", "艺术解说", name, artist, "世界名画"] + list(tags)) if t)
    blocks = [head]
    if hook:
        blocks.append(hook)
    if hl:
        blocks.append("本集看点：\n" + hl)
    if chap:
        blocks.append("章节时间戳：\n" + chap)
    blocks.append(tag_line)
    return "\n\n".join(blocks)


def run_longform(artwork: str, *, script_only: bool = False, config_path: Path | None = None) -> dict[str, Any]:
    cfg = load_config(config_path)
    script = generate_longform_script(artwork, cfg)
    artwork_en = str(script.get("artwork_en") or artwork)
    slug = slugify(artwork_en, fallback="artwork")
    wdir = work_dir(cfg, slug)
    ddir = deliverables_dir(cfg, slug)
    wdir.mkdir(parents=True, exist_ok=True)
    ddir.mkdir(parents=True, exist_ok=True)

    src = sources.resolve_artwork(
        query=artwork,
        cfg=cfg,
        expected_artist=str(script.get("artist") or ""),
        expected_title=artwork_en,
        met_query=str(script.get("met_query") or ""),
        dest_dir=wdir / "image",
    )
    # display metadata is script-driven; src only provides the image + its credit line
    disp_title = str(script.get("input_name") or artwork_en)
    disp_artist = str(script.get("artist") or "")
    disp_year = str(script.get("year") or "")

    sections = script.get("sections") or []
    _write_json(ddir / "script.json", script)
    (ddir / "narration.txt").write_text(str(script.get("narration") or ""), encoding="utf-8")
    _write_json(ddir / "source.json", src.to_dict())

    result: dict[str, Any] = {
        "status": "script_only" if script_only else "ok",
        "mode": "long",
        "artwork_input": artwork,
        "artwork_en": artwork_en,
        "slug": slug,
        "sections": len(sections),
        "total_chars": script.get("total_chars"),
        "image_source": src.source,
        "deliverables_dir": str(ddir),
        "work_dir": str(wdir),
        "script_error": script.get("_error"),
    }
    if not src.image_path:
        result.update(status="blocked", reason="no_image_found", notes=src.notes)
        return result

    pool = _build_image_pool(script, src, wdir, cfg)
    result["image_pool"] = len(pool)

    # thumbnail
    try:
        rnd.make_thumbnail(
            Path(src.image_path), ddir / f"{slug}_thumb.jpg",
            title=str(script.get("thumbnail_title") or src.title)[:12],
            subtitle=str(script.get("thumbnail_subtitle") or "世界名作解读"),
            font_path=str(cfg["font_path"]), title_font_path=str(cfg["title_font_path"]),
        )
        result["thumbnail"] = str(ddir / f"{slug}_thumb.jpg")
    except (OSError, ValueError) as exc:
        result["thumbnail_error"] = str(exc)

    intro_s = float(cfg.get("intro_seconds", 5))
    outro_s = float(cfg.get("outro_seconds", 10))

    if script_only:
        # estimate per-section timing for chapters + SRT preview
        offset = 0.0
        chapters: list[tuple[float, str]] = []
        srt_lines: list[str] = []
        srt_timings: list[tuple[float, float]] = []
        for i, sec in enumerate(sections):
            est = max(6.0, len(str(sec.get("narration") or "")) / 4.5)
            gstart = (0.0 if i == 0 else intro_s + offset)
            chapters.append((0.0 if i == 0 else gstart, str(sec.get("title") or f"第{i+1}章")))
            lines = [str(x) for x in (sec.get("subtitle_lines") or [])]
            for ln, (s, e) in zip(lines, rnd.distribute_timings(lines, est)):
                srt_lines.append(ln)
                srt_timings.append((intro_s + offset + s, intro_s + offset + e))
            offset += est
        rnd.write_srt(srt_lines, srt_timings, ddir / f"{slug}.srt")
        desc = _build_description(script, src, chapters)
        _write_json(ddir / "youtube_metadata.json", {
            "youtube_title": script.get("youtube_title"),
            "description": desc,
            "tags": script.get("tags") or [],
            "chapters": [{"time": _fmt_ts(t), "title": ti} for t, ti in chapters],
            "thumbnail_title": script.get("thumbnail_title"),
            "thumbnail_subtitle": script.get("thumbnail_subtitle"),
            "category_hint": "Education",
        })
        result["estimated_duration_sec"] = round(intro_s + offset + outro_s, 1)
        result["chapters"] = len(chapters)
        result["srt"] = str(ddir / f"{slug}.srt")
        return result

    # ---- full render ----
    credit_png = rnd.make_credit_png(
        wdir / "credit.png", width=int(cfg["output_width"]), height=int(cfg["output_height"]),
        title=src.title or artwork_en, artist=src.artist, date=src.date, credit=src.credit,
        font_path=str(cfg["font_path"]), title_font_path=str(cfg["title_font_path"]),
    )
    seg_dir = wdir / "segments"
    seg_dir.mkdir(parents=True, exist_ok=True)
    segments: list[Path] = []

    # intro
    title_card = rnd.make_title_card(
        wdir / "intro.jpg", width=int(cfg["output_width"]), height=int(cfg["output_height"]),
        title=src.title or artwork_en, artist=src.artist, year=src.date,
        channel=str(cfg.get("channel_name") or "名作背后"),
        font_path=str(cfg["font_path"]), title_font_path=str(cfg["title_font_path"]),
    )
    intro = rnd.render_shot(
        image_path=title_card, audio_path=None, duration=intro_s, subtitle_lines=[],
        credit_png=None, out_path=seg_dir / "seg_00_intro.mp4", work_dir=wdir, cfg=cfg,
        zoom_in=True, fade=True, fit_mode="cover", shot_id="intro",
    )
    if not intro.get("ok"):
        result.update(status="blocked", reason="render_failed", render_error=intro.get("error"), stage="intro")
        return result
    segments.append(seg_dir / "seg_00_intro.mp4")

    offset = 0.0
    chapters = []
    srt_lines = []
    srt_timings = []
    for i, sec in enumerate(sections):
        text = str(sec.get("narration") or "").strip()
        if not text:
            continue
        audio = tts.synthesize(text, wdir / "audio" / f"sec_{i:02d}", cfg)
        if not audio.get("ok"):
            result.update(status="blocked", reason="tts_failed", tts_error=audio.get("error"), stage=f"section_{i}")
            return result
        dur = float(audio["duration_sec"]) + 0.4
        img = pool[i % len(pool)]
        lines = [str(x) for x in (sec.get("subtitle_lines") or [])]
        shot = rnd.render_shot(
            image_path=img, audio_path=Path(audio["voice_wav"]), duration=dur,
            subtitle_lines=lines, credit_png=credit_png,
            out_path=seg_dir / f"seg_{i+1:02d}.mp4", work_dir=wdir, cfg=cfg,
            zoom_in=(i % 2 == 0), fade=False, shot_id=f"sec{i:02d}",
        )
        if not shot.get("ok"):
            result.update(status="blocked", reason="render_failed", render_error=shot.get("error"), stage=f"section_{i}")
            return result
        segments.append(seg_dir / f"seg_{i+1:02d}.mp4")

        gstart = 0.0 if i == 0 else intro_s + offset
        chapters.append((gstart, str(sec.get("title") or f"第{i+1}章")))
        for ln, (s, e) in zip(lines, rnd.distribute_timings(lines, dur)):
            srt_lines.append(ln)
            srt_timings.append((intro_s + offset + s, intro_s + offset + e))
        offset += dur

    # outro
    outro_card = rnd.make_outro_card(
        wdir / "outro.jpg", width=int(cfg["output_width"]), height=int(cfg["output_height"]),
        channel=str(cfg.get("channel_name") or "名作背后"), cta=str(cfg.get("subscribe_cta") or "订阅频道"),
        font_path=str(cfg["font_path"]), title_font_path=str(cfg["title_font_path"]),
    )
    outro = rnd.render_shot(
        image_path=outro_card, audio_path=None, duration=outro_s, subtitle_lines=[],
        credit_png=None, out_path=seg_dir / "seg_99_outro.mp4", work_dir=wdir, cfg=cfg,
        zoom_in=False, fade=True, fit_mode="cover", shot_id="outro",
    )
    if outro.get("ok"):
        segments.append(seg_dir / "seg_99_outro.mp4")

    concat = rnd.concat_segments(segments, ddir / f"{slug}.mp4", wdir)
    if not concat.get("ok"):
        result.update(status="blocked", reason="concat_failed", render_error=concat.get("error"))
        return result

    rnd.write_srt(srt_lines, srt_timings, ddir / f"{slug}.srt")
    desc = _build_description(script, src, chapters)
    _write_json(ddir / "youtube_metadata.json", {
        "youtube_title": script.get("youtube_title"),
        "description": desc,
        "tags": script.get("tags") or [],
        "chapters": [{"time": _fmt_ts(t), "title": ti} for t, ti in chapters],
        "thumbnail_title": script.get("thumbnail_title"),
        "thumbnail_subtitle": script.get("thumbnail_subtitle"),
        "category_hint": "Education",
    })

    total = intro_s + offset + (outro_s if outro.get("ok") else 0)
    result.update(
        video=str(ddir / f"{slug}.mp4"),
        duration_sec=round(total, 1),
        chapters=len(chapters),
        srt=str(ddir / f"{slug}.srt"),
        tts_provider=audio.get("provider"),
        concat_mode=concat.get("mode"),
    )
    return result
