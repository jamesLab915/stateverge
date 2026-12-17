#!/usr/bin/env python3
"""Cut vertical Shorts out of a published 16:9 Markets video.

The source burns its own captions into the frame, and those are far too small
once a 1920-wide frame is fitted into a 1080-wide phone screen. So the hook is
carried by a large overlay rendered here, and the source is cropped to 1400px
wide (keeping nearly the full caption width) before being scaled up - the
burned captions then read as a secondary layer rather than the main text.
"""
from __future__ import annotations

import argparse, json, subprocess, sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path("/Users/ziweizhang/StateVerge")
BRAND = ROOT / "assets/branding/stateverge_markets_channel"
SMARK = ROOT / "assets/branding/stateverge_watermark_sv/transparent_png/sv_s_icon_cropped_transparent.png"

W, H = 1080, 1920
CROP_W = 1400                      # of the 1920 source; keeps the caption line
PANEL_W, PANEL_H = 1080, int(1080 * 1080 / CROP_W)     # 1080 x 833
PANEL_Y = 660

CN = "/System/Library/Fonts/Hiragino Sans GB.ttc"
CN_BOLD, CN_REG = 2, 0
AV = "/System/Library/Fonts/Avenir Next.ttc"
AV_HEAVY, AV_DEMI, AV_REG = 8, 2, 7

RED = (241, 1, 13)
WHITE = (245, 247, 251)
GREY = (158, 165, 180)


def f_cn(size, bold=True):
    return ImageFont.truetype(CN, size, index=CN_BOLD if bold else CN_REG)


def f_av(size, idx=AV_DEMI):
    return ImageFont.truetype(AV, size, index=idx)


def wrap(d, text, font, max_w):
    """Character wrapping for CJK, word wrapping for Latin - breaking English
    mid-token orphans things like a trailing '%' onto its own line."""
    out = []
    for para in text.split("\n"):
        cjk = any("\u4e00" <= ch <= "\u9fff" for ch in para)
        units = list(para) if cjk else para.split(" ")
        joiner = "" if cjk else " "
        cur = ""
        for u in units:
            trial = u if not cur else cur + joiner + u
            if d.textlength(trial, font=font) > max_w and cur:
                out.append(cur); cur = u
            else:
                cur = trial
        out.append(cur)
    return out


def overlay(hook: str, kicker: str) -> Image.Image:
    """Transparent frame: hook on top, brand lockup at the bottom."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    # red rule + kicker
    d.rectangle([64, 196, 64 + 86, 196 + 8], fill=(*RED, 255))
    d.text((64, 232), kicker, font=f_av(34, AV_DEMI), fill=(*GREY, 255))

    has_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in hook)
    fh = f_cn(74) if has_cjk else f_av(78, AV_HEAVY)
    lines = wrap(d, hook, fh, W - 128)
    y = 300
    for ln in lines:
        # soft shadow so the hook survives any background
        d.text((66, y + 3), ln, font=fh, fill=(0, 0, 0, 170))
        d.text((64, y), ln, font=fh, fill=(*WHITE, 255))
        y += 96 if has_cjk else 92

    # bottom lockup
    s = Image.open(SMARK).convert("RGBA").resize((86, 86), Image.LANCZOS)
    im.alpha_composite(s, (64, H - 196))
    d.text((168, H - 188), "STATEVERGE", font=f_av(44, AV_HEAVY), fill=(*WHITE, 240))
    d.text((170, H - 134), "MARKETS", font=f_av(28, AV_REG), fill=(*GREY, 225))
    d.text((W - 64, H - 160), "FULL ANALYSIS >", font=f_av(32, AV_DEMI),
           fill=(*GREY, 230), anchor="ra")
    return im


def build(src: Path, start: float, dur: float, hook: str, kicker: str, out: Path) -> None:
    ov = out.with_suffix(".overlay.png")
    overlay(hook, kicker).save(ov)

    x0 = (1920 - CROP_W) // 2
    fc = (
        f"[0:v]crop={CROP_W}:1080:{x0}:0,scale=-2:{H},crop={W}:{H}:(iw-{W})/2:0,"
        f"gblur=sigma=42,eq=brightness=-0.24:saturation=0.62[bg];"
        f"[0:v]crop={CROP_W}:1080:{x0}:0,scale={PANEL_W}:{PANEL_H},"
        f"pad={PANEL_W}:{PANEL_H+8}:0:4:black@0[panel];"
        f"[bg][panel]overlay=0:{PANEL_Y}[v1];"
        f"[v1][1:v]overlay=0:0,format=yuv420p[v]"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{start}", "-t", f"{dur}", "-i", str(src),
        "-i", str(ov),
        "-filter_complex", fc,
        "-map", "[v]", "-map", "0:a?",
        "-c:v", "libx264", "-crf", "19", "-preset", "medium",
        "-r", "30", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", str(out),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-1200:], file=sys.stderr); sys.exit(1)
    ov.unlink(missing_ok=True)
    print(f"[short] {out.name}  {out.stat().st_size//1024//1024} MB")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", type=Path, required=True, help="JSON list of cuts")
    ap.add_argument("--outdir", type=Path, required=True)
    a = ap.parse_args()
    a.outdir.mkdir(parents=True, exist_ok=True)
    for c in json.loads(a.plan.read_text()):
        build(Path(c["src"]), c["start"], c["dur"], c["hook"], c["kicker"],
              a.outdir / c["out"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
