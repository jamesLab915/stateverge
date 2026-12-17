#!/usr/bin/env python3
"""StateVerge Music channel art — same visual system as long-form (SV Ambient Cinema).

Reuses ``generate_stateverge_watermark_sv_v1`` palette, fonts, NYC preview backplates,
and the official 800×800 channel watermark asset.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

_SCRIPTS = Path(__file__).resolve().parents[1]
_REPO = _SCRIPTS.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from generate_stateverge_watermark_sv_v1 import (  # noqa: E402
    BLACK,
    DEFAULT_OPACITY,
    GRAY,
    PRIMARY,
    RED,
    WHITE,
    _add_city_silhouette,
    _gradient_bg,
    _hex_rgba,
    _hex_rgb,
    _load_font,
    _scale_metrics,
    render_channel_square_800,
)

_WM_ROOT = _REPO / "assets" / "branding" / "stateverge_watermark_sv"
_OUT = _REPO / "assets" / "branding" / "stateverge_music_channel"
_FONT_SB = _REPO / "assets/fonts/Montserrat/Montserrat-SemiBold.ttf"
_FONT_LT = _REPO / "assets/fonts/Montserrat/Montserrat-Light.ttf"

MUSIC_SUBTITLE = "MUSIC"
MUSIC_TAGLINE = "ORIGINAL AI VOCAL SONGS · NYC CINEMATIC MV"


def _render_music_lockup(*, width: int, height: int) -> Image.Image:
    """SV lockup matching long-channel watermark; subtitle = MUSIC."""
    w, h = width, height
    m = _scale_metrics(320, 80, w, h)
    s = m["s"]
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = int(round(8 * s))
    box_s = int(round(52 * s))
    bx0, by0 = pad, (h - box_s) // 2
    bx1, by1 = bx0 + box_s, by0 + box_s
    radius = max(2, int(round(4 * s)))
    draw.rounded_rectangle((bx0, by0, bx1, by1), radius=radius, fill=_hex_rgba(BLACK, 0.92))
    line_w = max(1, int(round(2 * s)))
    draw.rectangle((bx0, by0, bx0 + line_w, by1), fill=_hex_rgba(RED, 0.55))
    f_s = _load_font(_FONT_SB, max(10, int(round(22 * s))))
    f_v = _load_font(_FONT_SB, max(10, int(round(22 * s))))
    cx, cy = (bx0 + bx1) // 2, (by0 + by1) // 2
    draw.text((cx - int(14 * s), cy - int(12 * s)), "S", font=f_s, fill=_hex_rgb(RED))
    draw.text((cx - int(2 * s), cy - int(12 * s)), "V", font=f_v, fill=_hex_rgb(WHITE))
    tx = bx1 + int(round(10 * s))
    f_title = _load_font(_FONT_SB, max(8, int(round(20 * s))))
    f_sub = _load_font(_FONT_LT, max(7, int(round(11 * s))))
    ty_title = by0 + int(round(6 * s))
    ty_sub = ty_title + int(round(24 * s))
    draw.text((tx, ty_title), PRIMARY, font=f_title, fill=_hex_rgb(WHITE))
    draw.text((tx, ty_sub), MUSIC_SUBTITLE, font=f_sub, fill=_hex_rgb(GRAY))
    return img


def _banner_background(w: int, h: int) -> Image.Image:
    preview = _WM_ROOT / "previews" / "preview_nyc_skyline.png"
    if preview.is_file():
        bg = Image.open(preview).convert("RGBA")
        return bg.resize((w, h), Image.Resampling.LANCZOS)
    bg = _gradient_bg(
        w,
        h,
        [(0.0, "#050810"), (0.45, "#0c1420"), (0.75, "#121a28"), (1.0, "#080c14")],
    )
    return _add_city_silhouette(bg, warm=False)


def generate_banner() -> Path:
    w, h = 2560, 1440
    bg = _banner_background(w, h)
    # Same lockup scale as long-channel 4K watermark, placed in YouTube safe text band.
    lockup = _render_music_lockup(width=1280, height=320)
    alpha = lockup.split()[3].point(lambda a: int(a * DEFAULT_OPACITY))
    lockup.putalpha(alpha)
    x = 640
    y = int(h * 0.42)
    bg.paste(lockup, (x, y), lockup)
    draw = ImageDraw.Draw(bg)
    tag_font = _load_font(_FONT_LT, 34)
    draw.text((x, y + 340), MUSIC_TAGLINE, font=tag_font, fill=_hex_rgb(GRAY))
    out = _OUT / "stateverge_music_banner_2560x1440.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    bg.convert("RGB").save(out, format="PNG", optimize=True)
    return out


def generate_avatar() -> Path:
    """Profile image: long-channel 800 watermark (red S) on ambient cinema plate."""
    src = _WM_ROOT / "full_color" / "stateverge_channel_watermark_800.png"
    if not src.is_file():
        src = _WM_ROOT / "transparent_png" / "stateverge_channel_watermark_800.png"
    out = _OUT / "stateverge_music_avatar_800x800.png"
    out.parent.mkdir(parents=True, exist_ok=True)

    if src.is_file():
        mark = Image.open(src).convert("RGBA")
    else:
        mark = render_channel_square_800(visible=False)

    # Dark ambient plate (matches long-channel preview grades)
    plate = _gradient_bg(800, 800, [(0.0, "#0A0A0A"), (0.5, "#12141a"), (1.0, "#0c1018")])
    plate = _add_city_silhouette(plate.convert("RGBA"), warm=False)
    # subtle vignette
    draw = ImageDraw.Draw(plate)
    draw.rectangle((0, 0, 799, 799), outline=_hex_rgba(GRAY, 0.22), width=2)

    mw, mh = mark.size
    scale = 0.72
    nw, nh = int(mw * scale), int(mh * scale)
    mark = mark.resize((nw, nh), Image.Resampling.LANCZOS)
    plate.paste(mark, ((800 - nw) // 2, (800 - nh) // 2 - 40), mark)

    f_sub = _load_font(_FONT_LT, 24)
    tw = draw.textlength(PRIMARY, font=_load_font(_FONT_SB, 28))
    draw.text(((800 - tw) / 2, 620), PRIMARY, font=_load_font(_FONT_SB, 28), fill=_hex_rgb(WHITE))
    sw = draw.textlength(MUSIC_SUBTITLE, font=f_sub)
    draw.text(((800 - sw) / 2, 658), MUSIC_SUBTITLE, font=f_sub, fill=_hex_rgb(GRAY))

    plate.convert("RGB").save(out, format="PNG", optimize=True)
    return out


def main() -> int:
    b = generate_banner()
    a = generate_avatar()
    print(f"OK banner={b}")
    print(f"OK avatar={a}")
    print("style=stateverge_watermark_sv (long-channel unified)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
