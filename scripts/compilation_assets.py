#!/usr/bin/env python3
"""Shared helpers for emotion-compilation chapters + thumbnails.

Used by build_emotion_compilation.py (to bake chapters/thumbnail at render
time) and by the retro tools add_compilation_chapters.py /
set_compilation_thumbnails.py.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path("/Users/ziweizhang/StateVerge")
for p in (str(REPO), str(REPO / "scripts"), str(REPO / "scripts" / "nyc_auto")):
    if p not in sys.path:
        sys.path.insert(0, p)

import json  # noqa: E402

from agents.music_video_renderer import probe_duration  # noqa: E402

CROSSFADE = 2.0
MIN_GAP = 11.0
MAX_CHAPTERS = 50
CHAPTERS_HEADER = "\U0001f3b5 Tracklist"

FONT_LATIN = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_CJK = "/System/Library/Fonts/Hiragino Sans GB.ttc"
W, H = 1280, 720

ZH_LEDGER = Path("/Volumes/SV_CACHE/stateverge_music_zh_channel_auto/ledger/mv_publish_ledger.json")
SUBLINE = {
    "en": "1 HOUR \u00b7 WORSHIP & PRAYER",
    "pd": "1 HOUR \u00b7 CLASSICAL",
    "zh": "\u4e00\u5c0f\u65f6 \u00b7 \u7eaf\u97f3\u4e50",
}


def _load(p: Path) -> dict:
    return json.loads(Path(p).read_text(encoding="utf-8"))


def _ts(t: float) -> str:
    t = int(round(t))
    h, m, s = t // 3600, (t % 3600) // 60, t % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def title_maps() -> dict[str, dict[str, str]]:
    en: dict[str, str] = {}
    try:
        a = _load(REPO / "data/music_library/en_v2/albums_en.json")
        for al in a.get("albums") or []:
            for t in al.get("tracks") or []:
                name = Path(str(t.get("audio_path") or t.get("audio_file") or "")).name
                if name and t.get("title"):
                    en[name] = str(t["title"]).strip()
    except (OSError, ValueError):
        pass
    pd: dict[str, str] = {}
    try:
        m = _load(REPO / "config/stateverge_public_domain_classic_title_map.json")
        pd = {k: str(v.get("song_title") or "").strip() for k, v in m.items()}
    except (OSError, ValueError):
        pass
    zh: dict[str, str] = {}
    try:
        led = _load(ZH_LEDGER)
        for r in (led.get("entries") or {}).values():
            tf, st = str(r.get("track_file") or ""), str(r.get("song_title") or "").strip()
            if tf and st:
                zh[tf] = st
    except (OSError, ValueError):
        pass
    return {"en": en, "pd": pd, "zh": zh}


def _resolve_title(ch: str, p: Path, tmaps: dict, tax: dict, bucket: str, n: int) -> str:
    tmap = tmaps.get(ch, {})
    if ch == "en":
        return tmap.get(p.name, p.stem)
    if ch == "pd":
        return tmap.get(f"{p.parent.name}/{p.stem}") or p.stem.replace("_", " ").title()
    if p.name in tmap:
        return tmap[p.name]
    label = (tax.get("emotions", {}).get(bucket, {}) or {}).get("zh") or bucket
    return f"{label} \u00b7 {n:02d}"


def chapters_from_sequence(ch: str, sequence: list[Path], audio_dur: float, tax: dict,
                           bucket: str, tmaps: dict | None = None) -> list[tuple[float, str]]:
    """Walk an ordered (possibly looped) track list with the crossfade math and
    return [(start_sec, title)] anchored at 0:00 with >=10s gaps."""
    if not sequence:
        return []
    tmaps = tmaps or title_maps()
    raw: list[tuple[float, str]] = []
    off = 0.0
    i = 0
    cache: dict[str, float] = {}
    while off < audio_dur - 5 and len(raw) < MAX_CHAPTERS * 2:
        p = sequence[i % len(sequence)]
        raw.append((off, _resolve_title(ch, p, tmaps, tax, bucket, i + 1)))
        d = cache.get(str(p))
        if d is None:
            d = probe_duration(p)
            cache[str(p)] = d
        off += max(1.0, d - CROSSFADE)
        i += 1
    cleaned: list[tuple[float, str]] = []
    for t, title in raw:
        if cleaned and t - cleaned[-1][0] < MIN_GAP:
            continue
        if cleaned and title == cleaned[-1][1]:
            title = f"{title} (cont.)"
        cleaned.append((t, title))
        if len(cleaned) >= MAX_CHAPTERS:
            break
    if cleaned:
        cleaned[0] = (0.0, cleaned[0][1])
    return cleaned


def chapters_block(chapters: list[tuple[float, str]]) -> str:
    if len(chapters) < 3:
        return ""
    return CHAPTERS_HEADER + "\n" + "\n".join(f"{_ts(t)} {title}" for t, title in chapters)


def merge_description(desc: str, block: str) -> str:
    if not block:
        return desc
    if CHAPTERS_HEADER in desc:
        return f"{desc.split(CHAPTERS_HEADER, 1)[0].rstrip()}\n\n{block}"
    return f"{desc.rstrip()}\n\n{block}"


def render_thumbnail(video: Path, big: str, ch: str, out: Path, sub: str | None = None) -> bool:
    from PIL import Image, ImageDraw, ImageFont
    if not big:
        return False
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    cjk = ch == "zh"
    sub = sub if sub is not None else SUBLINE.get(ch, "1 HOUR")
    out.parent.mkdir(parents=True, exist_ok=True)
    frame = out.with_suffix(".frame.jpg")
    vf = ("scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
          "eq=brightness=-0.10:saturation=1.12,drawbox=x=0:y=0:w=1280:h=720:color=black@0.40:t=fill")
    r = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                        "-ss", "300", "-i", str(video), "-frames:v", "1", "-vf", vf, "-q:v", "2", str(frame)],
                       capture_output=True, text=True)
    if r.returncode != 0 or not frame.is_file():
        return False
    big_fs = 150 if cjk else (78 if len(big) > 12 else 108)
    sub_fs = 56 if cjk else 48
    font = FONT_CJK if cjk else FONT_LATIN
    big_font = ImageFont.truetype(font, big_fs, index=0)
    sub_font = ImageFont.truetype(font, sub_fs, index=0)
    img = Image.open(frame).convert("RGB")
    d = ImageDraw.Draw(img)
    d.text((W / 2, H / 2 - 36), big, font=big_font, fill="white", anchor="mm",
           stroke_width=7, stroke_fill=(0, 0, 0))
    d.text((W / 2, H / 2 + 96), sub, font=sub_font, fill=(240, 240, 240), anchor="mm",
           stroke_width=4, stroke_fill=(0, 0, 0))
    img.save(out, "JPEG", quality=90)
    frame.unlink(missing_ok=True)
    return out.is_file()
