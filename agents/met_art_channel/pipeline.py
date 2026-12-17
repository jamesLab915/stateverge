"""Orchestrate: resolve artwork -> script -> (TTS -> render)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import render as rnd
from . import sources, tts
from .config import deliverables_dir, load_config, slugify, work_dir
from .script import generate_script


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _build_youtube_metadata(script: dict[str, Any], src: sources.ArtworkSource) -> dict[str, Any]:
    desc = (script.get("description") or "").strip()
    credit_bits = []
    if src.title:
        artwork_line = src.title + (f"（{src.artist}）" if src.artist else "")
        credit_bits.append(f"作品：{artwork_line}")
    if src.credit:
        credit_bits.append(f"图片来源：{src.credit}")
    if src.object_url:
        credit_bits.append(src.object_url)
    if src.is_public_domain:
        credit_bits.append("该作品属于公共领域 / Open Access (CC0)。")
    full_desc = desc + ("\n\n" + "\n".join(credit_bits) if credit_bits else "")
    return {
        "youtube_title": script.get("youtube_title") or f"名画解读：《{script.get('artwork_en')}》",
        "description": full_desc,
        "tags": script.get("tags") or [],
        "thumbnail_title": script.get("thumbnail_title") or (src.title or "")[:10],
        "thumbnail_subtitle": script.get("thumbnail_subtitle") or "世界名画解读",
        "category_hint": "Education",
    }


def run_one(
    artwork: str,
    *,
    script_only: bool = False,
    config_path: Path | None = None,
    mode: str | None = None,
) -> dict[str, Any]:
    cfg = load_config(config_path)
    effective_mode = (mode or str(cfg.get("mode") or "long")).lower()
    if effective_mode == "long":
        from .longform import run_longform

        return run_longform(artwork, script_only=script_only, config_path=config_path)
    script = generate_script(artwork, cfg)
    artwork_en = str(script.get("artwork_en") or artwork)
    slug = slugify(artwork_en, fallback="artwork")

    wdir = work_dir(cfg, slug)
    ddir = deliverables_dir(cfg, slug)
    wdir.mkdir(parents=True, exist_ok=True)
    ddir.mkdir(parents=True, exist_ok=True)

    # 1) resolve + download a public-domain image (Met first, then fallbacks)
    src = sources.resolve_artwork(
        query=artwork,
        cfg=cfg,
        expected_artist=str(script.get("artist") or ""),
        expected_title=artwork_en,
        met_query=str(script.get("met_query") or ""),
        dest_dir=wdir / "image",
    )

    # enrich source metadata from the script (Wikipedia/Commons don't give artist/date)
    if not src.artist:
        src.artist = str(script.get("artist") or "")
    if not src.date:
        src.date = str(script.get("year") or "")
    if not src.title:
        src.title = str(script.get("input_name") or artwork_en)

    narration = str(script.get("narration") or "")
    sub_lines = [str(x) for x in (script.get("subtitle_lines") or [])]

    # human-review deliverables (available even in --script-only)
    _write_json(ddir / "script.json", script)
    (ddir / "narration.txt").write_text(narration, encoding="utf-8")
    _write_json(ddir / "source.json", src.to_dict())
    yt_meta = _build_youtube_metadata(script, src)
    _write_json(ddir / "youtube_metadata.json", yt_meta)

    result: dict[str, Any] = {
        "status": "script_only" if script_only else "ok",
        "artwork_input": artwork,
        "artwork_en": artwork_en,
        "slug": slug,
        "image_source": src.source,
        "image_ok": bool(src.image_path),
        "is_public_domain": src.is_public_domain,
        "deliverables_dir": str(ddir),
        "work_dir": str(wdir),
        "script_error": script.get("_error"),
        "youtube_title": yt_meta["youtube_title"],
    }

    if not src.image_path:
        result["status"] = "blocked"
        result["reason"] = "no_image_found"
        result["notes"] = src.notes
        return result

    # thumbnail (image is available)
    try:
        rnd.make_thumbnail(
            Path(src.image_path),
            ddir / f"{slug}_thumb.jpg",
            title=yt_meta["thumbnail_title"],
            subtitle=yt_meta["thumbnail_subtitle"],
            font_path=str(cfg["font_path"]),
            title_font_path=str(cfg["title_font_path"]),
        )
        result["thumbnail"] = str(ddir / f"{slug}_thumb.jpg")
    except (OSError, ValueError) as exc:
        result["thumbnail_error"] = str(exc)

    if script_only:
        est = max(float(cfg.get("min_duration_seconds", 12)), len(narration) / 4.5 + float(cfg.get("tail_seconds", 1.8)))
        timings = rnd.distribute_timings(sub_lines, est)
        rnd.write_srt(sub_lines[: len(timings)], timings, ddir / f"{slug}.srt")
        result["estimated_duration_sec"] = round(est, 1)
        result["srt"] = str(ddir / f"{slug}.srt")
        return result

    # 2) narration audio
    audio = tts.synthesize(narration, wdir / "audio", cfg)
    if not audio.get("ok"):
        result["status"] = "blocked"
        result["reason"] = "tts_failed"
        result["tts_error"] = audio.get("error")
        return result

    duration = max(float(cfg.get("min_duration_seconds", 12)), float(audio["duration_sec"]) + float(cfg.get("tail_seconds", 1.8)))

    # final SRT with real timing
    timings = rnd.distribute_timings(sub_lines, duration)
    rnd.write_srt(sub_lines[: len(timings)], timings, ddir / f"{slug}.srt")

    # 3) credit overlay + render
    credit_png = rnd.make_credit_png(
        wdir / "credit.png",
        width=int(cfg["output_width"]),
        height=int(cfg["output_height"]),
        title=src.title or artwork_en,
        artist=src.artist,
        date=src.date,
        credit=src.credit,
        font_path=str(cfg["font_path"]),
        title_font_path=str(cfg["title_font_path"]),
    )
    render = rnd.render_video(
        image_path=Path(src.image_path),
        voice_wav=Path(audio["voice_wav"]),
        duration=duration,
        subtitle_lines=sub_lines,
        credit_png=credit_png,
        out_path=ddir / f"{slug}.mp4",
        work_dir=wdir,
        cfg=cfg,
    )
    if not render.get("ok"):
        result["status"] = "blocked"
        result["reason"] = "render_failed"
        result["render_error"] = render.get("error")
        return result

    result["video"] = str(ddir / f"{slug}.mp4")
    result["tts_provider"] = audio.get("provider")
    result["duration_sec"] = round(duration, 1)
    result["srt"] = str(ddir / f"{slug}.srt")
    result["subtitles_burned"] = render.get("subtitles_burned")
    return result


def run_batch(
    batch_file: Path,
    *,
    script_only: bool = False,
    config_path: Path | None = None,
    mode: str | None = None,
) -> list[dict[str, Any]]:
    names = [
        ln.strip()
        for ln in batch_file.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    results: list[dict[str, Any]] = []
    for name in names:
        try:
            results.append(run_one(name, script_only=script_only, config_path=config_path, mode=mode))
        except Exception as exc:  # noqa: BLE001 — keep batch going
            results.append({"status": "error", "artwork_input": name, "error": f"{type(exc).__name__}: {exc}"})
    return results
