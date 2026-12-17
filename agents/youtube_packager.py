"""YouTube metadata + review queue packaging for StateVerge Light."""
from __future__ import annotations

import json
import os
import random
import shutil
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.config_loader import CODE_ROOT
from agents.lyrics_loader import find_lyrics_for_music
from agents.mood_matcher import detect_mood
from agents.music_titles import pick_song_title, slugify, youtube_title
from agents.music_video_renderer import probe_duration

MOOD_TAG_POOL: dict[str, list[str]] = {
    "hope": ["healing music", "hopeful music", "gentle pop", "inspirational", "quiet mind"],
    "worship": ["worship music", "faith inspired", "gentle worship", "prayer music", "peaceful"],
    "piano": ["piano music", "instrumental piano", "study music", "calm piano", "relaxing"],
    "calm": ["calm music", "peaceful", "relaxing music", "gentle", "soft music"],
    "rain": ["rain ambience", "cozy music", "late night", "soft piano", "calm"],
    "night": ["night music", "city lights", "Manhattan", "sleep music", "ambient"],
    "sunset": ["sunset music", "ocean healing", "peaceful", "acoustic", "hopeful"],
    "ferry": ["ferry journey", "ocean breeze", "waterfront", "healing", "NYC"],
    "skyline": ["skyline", "city lights", "NYC music", "cinematic", "hopeful"],
    "manhattan": ["Manhattan", "NYC night", "city drive", "healing pop", "original music"],
    "hoboken": ["Hoboken", "skyline view", "waterfront", "gentle music", "peaceful"],
    "city_lights": ["city lights", "night drive", "worship pop", "healing", "ambient"],
    "morning": ["morning music", "sunrise", "new beginning", "uplifting", "acoustic"],
    "sunrise": ["sunrise", "morning hope", "gentle pop", "NYC", "peaceful"],
    "ocean": ["ocean healing", "calm waves", "peaceful", "ferry", "relaxing"],
    "healing": ["healing music", "gentle", "hope", "peaceful", "original song"],
    "faith": ["faith inspired", "hopeful", "gentle worship", "healing", "peace"],
}


def review_queue_root(cfg: dict[str, Any]) -> Path:
    return Path(str(cfg.get("review_queue_dir") or "/Volumes/SV_CACHE/stateverge_music_review"))


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_description_template() -> str:
    p = CODE_ROOT / "templates" / "stateverge_light_description.txt"
    if p.is_file():
        return p.read_text(encoding="utf-8").strip()
    return (
        "Original music by StateVerge Light · Music for Quiet Minds.\n\n"
        "Gentle healing music for quiet minds, study, prayer, and rest.\n\n"
        "#StateVergeLight #HealingMusic #PeacefulMusic"
    )


def _fallback_metadata(
    *,
    song_title: str,
    mood: str,
    channel: str,
    tagline: str,
    inspiration: dict[str, Any] | None = None,
) -> dict[str, Any]:
    insp = inspiration or {}
    thumb_sub = str(insp.get("thumbnail_subtitle") or tagline).replace("\\N", " ")
    yt_title = youtube_title(song_title)
    tags = list(MOOD_TAG_POOL.get(mood, MOOD_TAG_POOL["hope"]))
    tags.extend(["StateVerge Light", "original music", "healing music"])
    tags = list(dict.fromkeys(tags))[:15]

    desc_lines = [
        _load_description_template(),
        "",
        f"Song: {song_title}",
        f"Mood: {mood.replace('_', ' ').title()}",
        "",
        "Original Suno composition. No covers. No copyrighted lyrics.",
        "",
        str(insp.get("community_post") or "May this sound bring a little peace to your day."),
    ]
    return {
        "youtube_title": yt_title,
        "youtube_description": "\n".join(desc_lines).strip(),
        "youtube_tags": tags,
        "thumbnail_title": song_title,
        "thumbnail_subtitle": thumb_sub,
        "detected_mood": mood,
        "source": "fallback",
    }


def _call_openai_metadata(
    *,
    song_title: str,
    mood: str,
    persona: str,
    duration_sec: float,
    inspiration: dict[str, Any] | None,
    channel: str,
) -> dict[str, Any]:
    key = (os.environ.get("OPENAI_API_KEY") or "").strip()
    if not key:
        raise RuntimeError("OPENAI_API_KEY not set")

    insp = inspiration or {}
    user = {
        "song_title": song_title,
        "mood": mood,
        "persona": persona,
        "duration_sec": duration_sec,
        "channel": channel,
        "inspiration_theme": insp.get("theme"),
        "thumbnail_subtitle_hint": insp.get("thumbnail_subtitle"),
        "community_post_hint": insp.get("community_post"),
    }
    system = (
        "You write calm YouTube metadata for StateVerge Light (original healing music). "
        "Never invent lyrics. Never claim copyrighted ownership. "
        "Return JSON only with keys: youtube_title, youtube_description, youtube_tags, "
        "thumbnail_title, thumbnail_subtitle, detected_mood. "
        "Titles must be calm, inspirational, searchable. Descriptions short and clean."
    )
    body = {
        "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(user, ensure_ascii=False)},
        ],
        "temperature": 0.6,
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        raw = json.loads(resp.read().decode("utf-8", errors="replace"))
    txt = (((raw.get("choices") or [{}])[0] or {}).get("message") or {}).get("content") or ""
    data = json.loads(txt)
    if not isinstance(data, dict):
        raise ValueError("invalid metadata JSON")
    data["source"] = "openai"
    data["detected_mood"] = data.get("detected_mood") or mood
    if isinstance(data.get("youtube_tags"), list):
        data["youtube_tags"] = [str(t) for t in data["youtube_tags"]][:15]
    return data


def generate_youtube_metadata(
    *,
    music_file: Path,
    cfg: dict[str, Any],
    song_title: str | None = None,
    persona: str | None = None,
    mood_result: dict[str, Any] | None = None,
    inspiration: dict[str, Any] | None = None,
    visual_path: Path | str | None = None,
    use_openai: bool = True,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    music_file = music_file.expanduser().resolve()
    title = song_title or pick_song_title(music_file, rng=rng or random.Random())
    mood_info = mood_result or detect_mood(music_file, visual_path=visual_path)
    mood = str(mood_info.get("mood") or "hope")
    channel = str(cfg.get("channel_name") or "StateVerge Light")
    tagline = str(cfg.get("tagline") or "Music for Quiet Minds")
    dur = probe_duration(music_file) or 0.0

    meta: dict[str, Any]
    if use_openai:
        try:
            meta = _call_openai_metadata(
                song_title=title,
                mood=mood,
                persona=persona or "",
                duration_sec=dur,
                inspiration=inspiration,
                channel=channel,
            )
        except Exception as exc:
            meta = _fallback_metadata(
                song_title=title,
                mood=mood,
                channel=channel,
                tagline=tagline,
                inspiration=inspiration,
            )
            meta["openai_error"] = str(exc)
    else:
        meta = _fallback_metadata(
            song_title=title,
            mood=mood,
            channel=channel,
            tagline=tagline,
            inspiration=inspiration,
        )

    lyrics_path = find_lyrics_for_music(music_file, cfg=cfg)
    meta.update({
        "music_file": str(music_file),
        "song_title": title,
        "persona": persona,
        "mood_match": mood_info,
        "visual_mood_match_score": int(mood_info.get("score") or 0),
        "lyrics_status": "present" if lyrics_path else "missing",
        "generated_at": _utc(),
    })
    return meta


def build_review_package(
    *,
    song_slug: str,
    video_path: Path,
    thumbnail_path: Path | None,
    youtube_metadata: dict[str, Any],
    render_report: dict[str, Any],
    cfg: dict[str, Any],
    lyrics_path: Path | None = None,
    inspiration_cache_path: Path | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Copy render artifacts into review queue (no move of originals)."""
    root = review_queue_root(cfg) / song_slug
    plan = {
        "review_queue_dir": str(root),
        "song_slug": song_slug,
        "files": {
            "final.mp4": str(video_path),
            "thumbnail.jpg": str(thumbnail_path) if thumbnail_path else None,
            "youtube_metadata.json": str(root / "youtube_metadata.json"),
            "render_report.json": str(root / "render_report.json"),
            "lyrics.txt": str(root / "lyrics.txt") if lyrics_path else None,
            "inspiration_cache.json": str(root / "inspiration_cache.json") if inspiration_cache_path else None,
        },
        "dry_run": dry_run,
    }

    if dry_run:
        plan["status"] = "dry_run"
        return plan

    root.mkdir(parents=True, exist_ok=True)
    if video_path.is_file():
        dst_mp4 = root / "final.mp4"
        if video_path.resolve() != dst_mp4.resolve():
            shutil.copy2(video_path, dst_mp4)
    else:
        plan["files"]["final.mp4"] = None
    if thumbnail_path and thumbnail_path.is_file():
        shutil.copy2(thumbnail_path, root / "thumbnail.jpg")
    (root / "youtube_metadata.json").write_text(
        json.dumps(youtube_metadata, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (root / "render_report.json").write_text(
        json.dumps(render_report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    if lyrics_path and lyrics_path.is_file():
        shutil.copy2(lyrics_path, root / "lyrics.txt")
    if inspiration_cache_path and inspiration_cache_path.is_file():
        shutil.copy2(inspiration_cache_path, root / "inspiration_cache.json")

    plan["status"] = "packaged"
    plan["package_enabled"] = True
    return plan


def package_one(
    *,
    music_file: Path,
    cfg: dict[str, Any],
    video_path: Path | None = None,
    thumbnail_path: Path | None = None,
    render_report: dict[str, Any] | None = None,
    persona: str | None = None,
    inspiration: dict[str, Any] | None = None,
    use_openai: bool = True,
    dry_run: bool = False,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    music_file = music_file.expanduser().resolve()
    title = pick_song_title(music_file, rng=rng or random.Random())
    slug = slugify(title)
    visual = None
    if render_report:
        srcs = render_report.get("source_videos") or []
        if srcs:
            visual = Path(str(srcs[0]))

    mood_info = detect_mood(music_file, visual_path=visual)
    yt_meta = generate_youtube_metadata(
        music_file=music_file,
        cfg=cfg,
        song_title=title,
        persona=persona,
        mood_result=mood_info,
        inspiration=inspiration,
        visual_path=visual,
        use_openai=use_openai,
        rng=rng,
    )

    lyrics_path = find_lyrics_for_music(music_file, cfg=cfg)
    insp_cache = None
    if inspiration and inspiration.get("cache_file"):
        insp_cache = Path(str(inspiration["cache_file"]))

    report = render_report or {
        "status": "metadata_only",
        "music_file": str(music_file),
        "song_title": title,
        "packaged_at": _utc(),
    }

    vid = video_path
    if vid is None and render_report:
        out = render_report.get("output_file")
        if out:
            vid = Path(str(out))

    thumb = thumbnail_path
    if thumb is None and render_report:
        out = render_report.get("output_thumbnail")
        if out:
            thumb = Path(str(out))

    package = build_review_package(
        song_slug=slug,
        video_path=vid or (Path(str(cfg["output_dir"])) / f"{slug}.mp4"),
        thumbnail_path=thumb,
        youtube_metadata=yt_meta,
        render_report=report,
        cfg=cfg,
        lyrics_path=lyrics_path,
        inspiration_cache_path=insp_cache,
        dry_run=dry_run,
    )

    return {
        "status": package.get("status"),
        "song_slug": slug,
        "song_title": title,
        "youtube_metadata": yt_meta,
        "review_package": package,
        "lyrics_status": yt_meta.get("lyrics_status"),
        "detected_mood": yt_meta.get("detected_mood"),
        "visual_mood_match_score": yt_meta.get("visual_mood_match_score"),
    }


def package_batch(
    *,
    music_dir: Path,
    cfg: dict[str, Any],
    use_openai: bool = True,
    dry_run: bool = False,
    limit: int | None = None,
    rng: random.Random | None = None,
) -> dict[str, Any]:
    from agents.lyrics_audit import scan_audio_files

    songs = scan_audio_files(music_dir)
    if limit:
        songs = songs[:limit]
    results: list[dict[str, Any]] = []
    for music in songs:
        results.append(
            package_one(
                music_file=music,
                cfg=cfg,
                use_openai=use_openai,
                dry_run=dry_run,
                rng=rng,
            )
        )
    return {
        "status": "dry_run" if dry_run else "ok",
        "music_dir": str(music_dir),
        "count": len(results),
        "packages": results,
    }
