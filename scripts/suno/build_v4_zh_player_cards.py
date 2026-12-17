#!/usr/bin/env python3
"""Render a 'music player' style static frame for each StateVerge V4 ZH healing
track, then mux it with the full-length audio into an upload-ready MP4.

Reuses the shared StateVerge brand palette / gradient / city-silhouette helpers
from generate_stateverge_watermark_sv_v1.py so the look matches the rest of
the music-channel brand family.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from generate_stateverge_watermark_sv_v1 import (  # noqa: E402
    BLACK,
    GRAY,
    RED,
    WHITE,
    _add_city_silhouette,
    _gradient_bg,
    _hex_rgb,
    _hex_rgba,
)

CATALOG = Path(__file__).parent / "stateverge_music_v4_zh_catalog.json"
AUDIO_DIR = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/sv_v4_zh_healing_00")
OUT_DIR = Path("/Volumes/SV_CACHE/renders/stateverge_music_v4_zh_player")
OUT_DIR.mkdir(parents=True, exist_ok=True)

FONT_ZH_BOLD = Path("/System/Library/Fonts/STHeiti Medium.ttc")
FONT_ZH = Path("/System/Library/Fonts/Hiragino Sans GB.ttc")
FONT_LATIN_SB = _SCRIPTS.parent / "assets/fonts/Montserrat/Montserrat-SemiBold.ttf"
LOGO_PATH = _SCRIPTS.parent / "assets/branding/stateverge_watermark_sv/transparent_png/sv_s_icon_cropped_transparent.png"

W, H = 1920, 1080
FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"

# audio index -> filename (from the batch-auto download log)
DRIVING_DIR = Path("/Volumes/Stateverge/MASTER_IMPORT/FROM_8TB_M2/driving")
DRIVING_CLIPS = sorted(DRIVING_DIR.glob("*.MP4")) + sorted(DRIVING_DIR.glob("*.mp4"))
ART_BOX = (420, 360, 680, 620)  # x0, y0, x1, y1 — must match build_frame()'s art_box

AUDIO_FILES = {
    1: "sv_v4_zh_healing_00_001.m4a",
    2: "sv_v4_zh_healing_00_002.m4a",
    3: "sv_v4_zh_healing_00_003.wav",
    4: "sv_v4_zh_healing_00_004.wav",
    5: "sv_v4_zh_healing_00_005.m4a",
    6: "sv_v4_zh_healing_00_006.wav",
    7: "sv_v4_zh_healing_00_007.m4a",
    8: "sv_v4_zh_healing_00_008.wav",
    9: "sv_v4_zh_healing_00_009.wav",
    10: "sv_v4_zh_healing_00_010.m4a",
    11: "sv_v4_zh_healing_00_011.wav",
    12: "sv_v4_zh_healing_00_012.m4a",
}


def _font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size=size)


def probe_duration(path: Path) -> float:
    r = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of",
         "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=False,
    )
    try:
        return float((r.stdout or "0").strip())
    except ValueError:
        return 0.0


def fmt_time(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    return f"{m:02d}:{s:02d}"


def rounded_panel(img: Image.Image, box: tuple[int, int, int, int], radius: int, fill_rgba: tuple[int, int, int, int]) -> None:
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    d.rounded_rectangle(box, radius=radius, fill=fill_rgba)
    img.alpha_composite(overlay)


def build_frame(title: str, subtitle_quote: str, duration_sec: float, track_no: int) -> Image.Image:
    bg = _gradient_bg(W, H, [(0.0, "#1a0a0a"), (0.55, BLACK), (1.0, "#000000")])
    bg = _add_city_silhouette(bg, warm=True)

    # dim overlay for legibility
    dim = Image.new("RGBA", (W, H), (0, 0, 0, 90))
    bg.alpha_composite(dim)

    panel_box = (360, 300, 1560, 800)
    rounded_panel(bg, panel_box, 28, _hex_rgba(BLACK, 0.55))

    draw = ImageDraw.Draw(bg)

    # album art square (dark panel only, no SV mark — logo now lives bottom-right)
    art_box = (420, 360, 680, 620)
    art_grad = _gradient_bg(260, 260, [(0.0, "#241414"), (1.0, "#100a0a")])
    mask = Image.new("L", (260, 260), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 260, 260), radius=20, fill=255)
    bg.paste(art_grad, (art_box[0], art_box[1]), mask)

    # title / subtitle / quote
    title_font = _font(FONT_ZH_BOLD, 56)
    sub_font = _font(FONT_ZH, 28)
    quote_font = _font(FONT_ZH, 22)
    tx = 720
    draw.text((tx, 390), title, font=title_font, fill=WHITE, anchor="lm")
    draw.text((tx, 445), "恩典之家 · 国语疗愈音乐", font=sub_font, fill=_hex_rgb(GRAY), anchor="lm")
    quote = subtitle_quote if len(subtitle_quote) <= 26 else subtitle_quote[:25] + "…"
    draw.text((tx, 485), quote, font=quote_font, fill=_hex_rgba(GRAY, 0.9)[:3], anchor="lm")

    # progress bar
    bar_x0, bar_x1, bar_y = 720, 1480, 590
    draw.line((bar_x0, bar_y, bar_x1, bar_y), fill=_hex_rgba(WHITE, 0.25), width=6)
    fill_x = bar_x0 + int((bar_x1 - bar_x0) * 0.04)
    draw.line((bar_x0, bar_y, fill_x, bar_y), fill=_hex_rgb(RED), width=6)
    draw.ellipse((fill_x - 8, bar_y - 8, fill_x + 8, bar_y + 8), fill=WHITE)

    time_font = _font(FONT_LATIN_SB, 22)
    draw.text((bar_x0, bar_y + 22), "00:00", font=time_font, fill=_hex_rgb(GRAY), anchor="lm")
    draw.text((bar_x1, bar_y + 22), fmt_time(duration_sec), font=time_font, fill=_hex_rgb(GRAY), anchor="rm")

    # transport controls
    cy = 700
    cx = (bar_x0 + bar_x1) // 2
    # prev
    draw.polygon([(cx - 90, cy - 22), (cx - 90, cy + 22), (cx - 60, cy)], fill=WHITE)
    draw.rectangle((cx - 96, cy - 22, cx - 90, cy + 22), fill=WHITE)
    # play (red circle + white triangle)
    draw.ellipse((cx - 45, cy - 45, cx + 45, cy + 45), fill=_hex_rgb(RED))
    draw.polygon([(cx - 14, cy - 24), (cx - 14, cy + 24), (cx + 22, cy)], fill=WHITE)
    # next
    draw.polygon([(cx + 60, cy - 22), (cx + 60, cy + 22), (cx + 90, cy)], fill=WHITE)
    draw.rectangle((cx + 90, cy - 22, cx + 96, cy + 22), fill=WHITE)

    # decorative waveform strip
    import random
    rng = random.Random(track_no)
    wf_y = 335
    for i in range(60):
        h = rng.randint(4, 22)
        x = 720 + i * 12
        if x > 1480:
            break
        draw.line((x, wf_y - h, x, wf_y + h), fill=_hex_rgba(GRAY, 0.5), width=3)

    # brand logo — real StateVerge S monogram, bottom-right corner
    logo = Image.open(LOGO_PATH).convert("RGBA")
    logo_size = 140
    logo = logo.resize((logo_size, logo_size), Image.LANCZOS)
    bg.alpha_composite(logo, (W - logo_size - 50, H - logo_size - 50))

    return bg.convert("RGB")


def build_rounded_mask(size: int, radius: int, path: Path) -> None:
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size, size), radius=radius, fill=255)
    mask.save(path)


def main() -> int:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    variants = catalog[0]["prompt_variants"]

    art_w = ART_BOX[2] - ART_BOX[0]
    art_h = ART_BOX[3] - ART_BOX[1]
    mask_path = OUT_DIR / "_art_mask.png"
    build_rounded_mask(art_w, 20, mask_path)

    for idx, variant in enumerate(variants, start=1):
        title = variant["title"]
        quotes = variant.get("quotes") or []
        quote = quotes[0] if quotes else ""
        audio_name = AUDIO_FILES[idx]
        audio_path = AUDIO_DIR / audio_name
        if not audio_path.is_file():
            print(f"SKIP {idx}: missing audio {audio_path}")
            continue
        dur = probe_duration(audio_path)

        frame = build_frame(title, quote, dur, idx)
        frame_path = OUT_DIR / f"{idx:02d}_{title}_frame.jpg"
        frame.save(frame_path, quality=92)

        video_path = OUT_DIR / f"{idx:02d}_{title}.mp4"
        thumb_path = OUT_DIR / f"{idx:02d}_{title}_thumb.jpg"

        clip = DRIVING_CLIPS[(idx - 1) % len(DRIVING_CLIPS)]
        start_offset = (idx * 37) % 20  # a bit of variety when the same clip repeats

        filter_complex = (
            f"[1:v]scale={art_w}:{art_h}:force_original_aspect_ratio=increase,"
            f"crop={art_w}:{art_h},setsar=1,format=rgba[drv];"
            f"[drv][2:v]alphamerge[drv_round];"
            f"[0:v][drv_round]overlay={ART_BOX[0]}:{ART_BOX[1]}:format=auto[vout]"
        )
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
             "-loop", "1", "-i", str(frame_path),
             "-stream_loop", "-1", "-ss", str(start_offset), "-i", str(clip),
             "-loop", "1", "-i", str(mask_path),
             "-i", str(audio_path),
             "-filter_complex", filter_complex,
             "-map", "[vout]", "-map", "3:a",
             "-c:v", "libx264", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "192k",
             "-shortest", "-movflags", "+faststart",
             str(video_path)],
            check=True,
        )
        subprocess.run(
            [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
             "-i", str(frame_path), "-vf", "scale=1280:720", "-q:v", "2", str(thumb_path)],
            check=True,
        )
        print(f"OK {idx:02d}: {video_path.name}  ({fmt_time(dur)})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
