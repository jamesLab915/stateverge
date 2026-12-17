"""Inspiration captions for StateVerge Light MV center layer (not lyrics)."""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from agents.encouragement_subtitles import SubtitleCue
from agents.scripture_quotes import apply_opening_scripture

THEMES = [
    "hope",
    "perseverance",
    "healing",
    "loneliness",
    "faith",
    "rest",
    "growth",
    "resilience",
    "starting_over",
    "quiet_strength",
]

FALLBACK_BLOCKS: list[list[str]] = [
    ["Keep going.", "Your story is not finished."],
    ["Some days feel heavy.", "Keep moving anyway."],
    ["Progress is often invisible.", "Until one day it isn't."],
    ["Maybe nobody noticed.", "But you've been trying."],
    ["The road feels long.", "But you are still moving."],
    ["Rest is not failure.", "It is part of the journey."],
    ["The light still shines.", "Even in the darkest night."],
    ["Grace meets you", "where strength runs out."],
    ["You did enough today.", "Peace is allowed."],
    ["The story isn't over.", "Not yet."],
    ["Small steps count.", "Tomorrow can be softer."],
    ["Breathe.", "You are still here."],
    ["Even here,", "there is hope."],
    ["Nobody noticed.", "But you kept going."],
    ["You are closer", "than you think."],
    ["Hold on to the quiet hope.", "This season will pass."],
]

SYSTEM_PROMPT = """You are the inspiration writer for StateVerge Light.

Brand:
StateVerge Light
Music for Quiet Minds

Your job is NOT to write lyrics.
Your job is to write short cinematic encouragement captions for original music videos.

Style:
- gentle
- hopeful
- emotionally intelligent
- faith inspired but universal
- not preachy
- not cheesy
- not motivational speaker style
- short sentences
- cinematic
- quiet
- suitable for NYC night, ocean, ferry, skyline visuals
- maximum 12 words per line

Themes:
- hope
- perseverance
- healing
- loneliness
- faith
- rest
- growth
- resilience
- starting over
- quiet strength

Avoid:
- politics
- celebrity references
- Bible verse citations
- religious arguments
- copyrighted lyrics
- toxic positivity
- hustle culture
- fake promises
- dramatic tragedy
- explicit content

Rules:
- Do not write song lyrics.
- Do not rhyme intentionally.
- Do not mention specific artists.
- Make the captions feel like quiet thoughts during a night drive through Manhattan.
- Keep each subtitle text 1–2 short lines.
- Return JSON only.

Required JSON keys:
theme, opening_text, closing_text, thumbnail_subtitle, subtitle_lines, shorts_quotes, community_post

subtitle_lines is an array of objects with: text (string, use \\n for line break), start_hint (number seconds)."""


def _music_hash(music_file: Path) -> str:
    p = music_file.expanduser().resolve()
    try:
        st = p.stat()
        blob = f"{p}|{st.st_size}|{int(st.st_mtime)}"
    except OSError:
        blob = str(p)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def inspiration_cache_dir(cfg: dict[str, Any]) -> Path:
    return Path(str(cfg["cache_dir"])) / "inspiration"


def cache_path_for(music_file: Path, duration_mode: str, theme: str, cfg: dict[str, Any]) -> Path:
    h = _music_hash(music_file)
    safe_theme = re.sub(r"[^\w\-]+", "_", theme.lower()).strip("_") or "hope"
    return inspiration_cache_dir(cfg) / f"{h}_{duration_mode}_{safe_theme}.json"


def _line_count_bounds(duration_mode: str) -> tuple[int, int, float, float]:
    if duration_mode == "mix_30m":
        return 30, 60, 20.0, 40.0
    if duration_mode == "sleep_2h":
        return 30, 60, 60.0, 120.0
    return 12, 24, 8.0, 15.0


def _inspiration_gap_bounds(duration_mode: str) -> tuple[float, float, float]:
    """Center-layer inspiration cue spacing (seconds)."""
    if duration_mode == "sleep_2h":
        return 60.0, 120.0, 4.0
    if duration_mode == "mix_30m":
        return 20.0, 35.0, 3.5
    return 10.0, 20.0, 3.0


def _trim_line(text: str, *, max_words: int = 12) -> str:
    lines = []
    for ln in text.replace("\\n", "\n").splitlines():
        words = ln.split()
        if len(words) > max_words:
            words = words[:max_words]
        lines.append(" ".join(words))
    return "\\N".join([ln for ln in lines if ln.strip()])


def _validate_payload(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    for key in ("theme", "opening_text", "closing_text", "thumbnail_subtitle", "community_post"):
        if not str(data.get(key) or "").strip():
            errors.append(f"missing {key}")
    if not isinstance(data.get("subtitle_lines"), list):
        errors.append("subtitle_lines must be array")
    if not isinstance(data.get("shorts_quotes"), list):
        errors.append("shorts_quotes must be array")
    return errors


def _normalize_payload(data: dict[str, Any], *, duration_mode: str, video_duration: float) -> dict[str, Any]:
    min_lines, max_lines, gap_lo, gap_hi = _line_count_bounds(duration_mode)
    out = dict(data)
    out["opening_text"] = _trim_line(str(out.get("opening_text") or ""))
    out["closing_text"] = _trim_line(str(out.get("closing_text") or ""))
    out["thumbnail_subtitle"] = _trim_line(str(out.get("thumbnail_subtitle") or ""), max_words=10)

    lines_in: list[dict[str, Any]] = []
    for raw in out.get("subtitle_lines") or []:
        if isinstance(raw, dict):
            text = _trim_line(str(raw.get("text") or ""))
            if text:
                lines_in.append({"text": text, "start_hint": float(raw.get("start_hint") or 0)})

    if len(lines_in) < min_lines:
        fb = _fallback_payload(
            out.get("theme") or "hope",
            duration_mode,
            video_duration,
            seed_key=str(out.get("seed_key") or ""),
        )
        seen = {x["text"] for x in lines_in}
        for item in fb["subtitle_lines"]:
            if item["text"] not in seen:
                lines_in.append(item)
                seen.add(item["text"])
            if len(lines_in) >= min_lines:
                break

    lines_in = lines_in[:max_lines]
    lines_in = _redistribute_hints(lines_in, video_duration, duration_mode, gap_lo, gap_hi)
    out["subtitle_lines"] = lines_in

    quotes = [str(q).strip() for q in (out.get("shorts_quotes") or []) if str(q).strip()]
    if len(quotes) < 2:
        quotes = [
            out["thumbnail_subtitle"].replace("\\N", " "),
            out["closing_text"].replace("\\N", " "),
        ]
    out["shorts_quotes"] = quotes[:6]
    return out


def _redistribute_hints(
    lines: list[dict[str, Any]],
    video_duration: float,
    duration_mode: str,
    gap_lo: float,
    gap_hi: float,
) -> list[dict[str, Any]]:
    if not lines or video_duration <= 0:
        return lines
    title_skip = 8.0
    close_reserve = 8.0
    usable = max(10.0, video_duration - title_skip - close_reserve)
    n = len(lines)
    step = usable / max(n, 1)
    step = max(step, gap_lo)
    step = min(step, gap_hi)
    out: list[dict[str, Any]] = []
    t = title_skip
    for item in lines:
        out.append({"text": item["text"], "start_hint": round(t, 1)})
        t += step
        if t >= video_duration - close_reserve:
            break
    return out


def _fallback_payload(
    theme: str,
    duration_mode: str,
    video_duration: float,
    *,
    seed_key: str = "",
) -> dict[str, Any]:
    seed = hash(f"{seed_key}:{theme}:{duration_mode}") & 0xFFFFFFFF
    r = random.Random(seed)
    blocks = list(FALLBACK_BLOCKS)
    r.shuffle(blocks)
    opening = blocks[0]
    closing = blocks[1] if len(blocks) > 1 else blocks[0]
    min_lines, max_lines, gap_lo, gap_hi = _line_count_bounds(duration_mode)
    count = min(max_lines, max(min_lines, int(video_duration / ((gap_lo + gap_hi) / 2))))
    subtitle_lines = []
    for i, block in enumerate(blocks[:count]):
        subtitle_lines.append({
            "text": "\\N".join(block),
            "start_hint": 0.0,
        })
    payload = {
        "theme": theme,
        "opening_text": "\\N".join(opening),
        "closing_text": "\\N".join(closing),
        "thumbnail_subtitle": opening[0],
        "subtitle_lines": subtitle_lines,
        "shorts_quotes": [
            " ".join(opening),
            " ".join(closing),
            "Progress is often invisible. Until one day it isn't.",
        ],
        "community_post": f"{opening[0]} {opening[-1]} Keep going. Your story is not finished.",
        "source": "fallback",
    }
    return _normalize_payload(payload, duration_mode=duration_mode, video_duration=video_duration)


def _call_openai(
    *,
    music_file: Path,
    persona: str,
    duration_mode: str,
    material_tags: list[str],
    mood_tags: list[str],
    video_duration: float,
    theme: str,
) -> dict[str, Any]:
    key = (os.environ.get("OPENAI_API_KEY") or "").strip()
    if not key:
        raise RuntimeError("OPENAI_API_KEY not set")

    min_lines, max_lines, gap_lo, gap_hi = _line_count_bounds(duration_mode)
    user_msg = {
        "music_file": str(music_file.name),
        "persona": persona,
        "duration_mode": duration_mode,
        "video_duration_sec": video_duration,
        "theme": theme,
        "material_tags": material_tags,
        "mood_tags": mood_tags,
        "subtitle_density": {
            "min_lines": min_lines,
            "max_lines": max_lines,
            "gap_seconds": [gap_lo, gap_hi],
        },
    }
    body = {
        "model": os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(user_msg, ensure_ascii=False)},
        ],
        "temperature": 0.7,
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = json.loads(resp.read().decode("utf-8", errors="replace"))
    txt = (((raw.get("choices") or [{}])[0] or {}).get("message") or {}).get("content") or ""
    data = json.loads(txt)
    if not isinstance(data, dict):
        raise ValueError("OpenAI response is not a JSON object")
    errs = _validate_payload(data)
    if errs:
        raise ValueError("; ".join(errs))
    data["source"] = "openai"
    return _normalize_payload(data, duration_mode=duration_mode, video_duration=video_duration)


def generate_inspiration(
    *,
    music_file: Path,
    persona: str,
    duration_mode: str = "single",
    material_tags: list[str] | None = None,
    mood_tags: list[str] | None = None,
    video_duration: float,
    theme: str | None = None,
    cfg: dict[str, Any],
    refresh: bool = False,
    use_openai: bool = True,
) -> dict[str, Any]:
    music_file = music_file.expanduser().resolve()
    chosen_theme = (theme or random.choice(THEMES)).strip().lower()
    cache_file = cache_path_for(music_file, duration_mode, chosen_theme, cfg)

    if not refresh and cache_file.is_file():
        try:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            if isinstance(cached, dict) and cached.get("subtitle_lines"):
                cached["cache_file"] = str(cache_file)
                cached["cache_hit"] = True
                if cfg.get("opening_scripture_enabled"):
                    lang = str(cfg.get("subtitle_language") or "en")
                    cached = apply_opening_scripture(
                        cached,
                        seed_key=_music_hash(music_file),
                        theme=chosen_theme,
                        lang=lang,
                    )
                return cached
        except (json.JSONDecodeError, OSError):
            pass

    payload: dict[str, Any] | None = None
    if use_openai:
        try:
            payload = _call_openai(
                music_file=music_file,
                persona=persona,
                duration_mode=duration_mode,
                material_tags=material_tags or [],
                mood_tags=mood_tags or [],
                video_duration=video_duration,
                theme=chosen_theme,
            )
        except Exception as exc:
            payload = _fallback_payload(
                chosen_theme, duration_mode, video_duration, seed_key=_music_hash(music_file)
            )
            payload["openai_error"] = str(exc)
    else:
        payload = _fallback_payload(
            chosen_theme, duration_mode, video_duration, seed_key=_music_hash(music_file)
        )

    payload = _normalize_payload(payload, duration_mode=duration_mode, video_duration=video_duration)
    if cfg.get("opening_scripture_enabled"):
        lang = str(cfg.get("subtitle_language") or "en")
        payload = apply_opening_scripture(
            payload,
            seed_key=_music_hash(music_file),
            theme=chosen_theme,
            lang=lang,
        )
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    payload["cache_file"] = str(cache_file)
    payload["cache_hit"] = False
    return payload


def inspiration_to_center_cues(
    payload: dict[str, Any],
    video_duration: float,
    *,
    duration_mode: str = "single",
    title_skip: float = 8.0,
) -> list[SubtitleCue]:
    """Convert inspiration JSON to center-layer SubtitleCue list."""
    gap_lo, gap_hi, hold = _inspiration_gap_bounds(duration_mode)
    cues: list[SubtitleCue] = []

    # opening_text is burned above song title in the opening — no duplicate center cue

    close_text = str(payload.get("closing_text") or "").strip()
    close_start = max(video_duration - 7.5, title_skip + 2.0)

    for item in payload.get("subtitle_lines") or []:
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or "").strip()
        if not text:
            continue
        start = float(item.get("start_hint") or 0)
        if start < title_skip:
            start = title_skip + 1.0
        if start >= close_start - 1.0:
            continue
        end = min(start + hold, close_start - 0.5)
        if end > start:
            cues.append(SubtitleCue(start=start, end=end, text=text))

    if close_text:
        cues.append(SubtitleCue(start=close_start, end=video_duration - 0.3, text=close_text))

    cues.sort(key=lambda c: c.start)
    return cues
