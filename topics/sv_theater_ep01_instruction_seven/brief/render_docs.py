"""Typeset the four document shots (f01 f02 f06 f07) instead of diffusing them.

SDXL cannot render legible text, and this film's hook IS a legible date.
So the documents are laid out deterministically, then treated photographically:
paper tint, uneven lighting, shallow depth of field, vignette, grain, slight skew.
"""
from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

T = Path("/Users/ziweizhang/StateVerge/topics/sv_theater_ep01_instruction_seven")
GEN = T / "assets/generated"
W, H = 3840, 2160
F = "/System/Library/Fonts/Supplemental/"
random.seed(7)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(F + name, size)


MONO, MONO_B = "Courier New.ttf", "Courier New Bold.ttf"
SERIF, SERIF_B = "Times New Roman.ttf", "Times New Roman Bold.ttf"
SANS_B = "Arial Bold.ttf"

INK = (28, 28, 32)
INK_SOFT = (70, 70, 76)


def paper(w: int, h: int) -> Image.Image:
    """Off-white stock with fibre noise and a soft directional falloff."""
    base = Image.new("RGB", (w, h), (238, 236, 230))
    px = base.load()
    for _ in range(w * h // 240):
        x, y = random.randrange(w), random.randrange(h)
        v = random.randint(-9, 6)
        r, g, b = px[x, y]
        px[x, y] = (max(0, r + v), max(0, g + v), max(0, b + v))
    # light falls off to the right and bottom (window on the left)
    grad = Image.new("L", (w, h))
    gd = ImageDraw.Draw(grad)
    for i in range(0, w, 8):
        gd.rectangle([i, 0, i + 8, h], fill=int(26 + 46 * (i / w)))
    grad = grad.filter(ImageFilter.GaussianBlur(160))
    shade = Image.new("RGB", (w, h), (0, 0, 0))
    return Image.composite(shade, base, grad.point(lambda v: int(v * 0.30)))


def photographic(img: Image.Image, focus_y: float, band: float = 0.17,
                 angle: float = 1.4) -> Image.Image:
    """Fake shallow DOF around a focal band, then skew, vignette and grain."""
    blurred = img.filter(ImageFilter.GaussianBlur(11))
    mask = Image.new("L", img.size, 0)
    md = ImageDraw.Draw(mask)
    fy, bh = focus_y * img.height, band * img.height
    for y in range(0, img.height, 4):
        d = abs(y - fy) / bh
        md.rectangle([0, y, img.width, y + 4], fill=int(255 * min(1.0, max(0.0, (d - 0.55) * 1.3))))
    mask = mask.filter(ImageFilter.GaussianBlur(70))
    img = Image.composite(blurred, img, mask)

    # oversize before rotating, then centre-crop back, so the skew leaves no
    # empty corner wedges in frame
    w0, h0 = img.size
    big = img.resize((int(w0 * 1.07), int(h0 * 1.07)), Image.LANCZOS)
    big = big.rotate(angle, resample=Image.BICUBIC, expand=False)
    l, t = (big.width - w0) // 2, (big.height - h0) // 2
    img = big.crop((l, t, l + w0, t + h0))
    vig = Image.new("L", img.size, 0)
    ImageDraw.Draw(vig).ellipse(
        [-img.width * 0.22, -img.height * 0.30,
         img.width * 1.22, img.height * 1.30], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(300))
    img = Image.composite(img, Image.new("RGB", img.size, (14, 13, 14)), vig)

    g = Image.effect_noise(img.size, 11).convert("L").point(lambda v: v // 2 + 64)
    return Image.blend(img, Image.merge("RGB", (g, g, g)), 0.055)


# ---------------------------------------------------------------- f01: K-1
def f01() -> Image.Image:
    im = paper(W, H)
    d = ImageDraw.Draw(im)
    d.rectangle([150, 150, W - 150, H - 120], outline=INK, width=5)
    d.line([980, 150, 980, 620], fill=INK, width=5)
    d.line([150, 620, W - 150, 620], fill=INK, width=5)
    d.line([2760, 150, 2760, 620], fill=INK, width=5)

    d.text((200, 205), "SCHEDULE K-1", font=font(SANS_B, 108), fill=INK)
    d.text((205, 335), "(Form 1041)", font=font(SERIF, 70), fill=INK)
    d.text((205, 440), "Department of the Treasury", font=font(SERIF, 46), fill=INK_SOFT)
    d.text((205, 500), "Internal Revenue Service", font=font(SERIF, 46), fill=INK_SOFT)

    d.text((1040, 200), "Beneficiary's Share of Income, Deductions,",
           font=font(SERIF_B, 82), fill=INK)
    d.text((1040, 300), "Credits, etc.", font=font(SERIF_B, 82), fill=INK)
    d.text((1040, 430), "For calendar year 2025, or tax year beginning _______ , 2025",
           font=font(SERIF, 52), fill=INK_SOFT)
    d.text((1040, 505), "See separate instructions.", font=font(SERIF, 52), fill=INK_SOFT)
    d.text((2830, 215), "OMB No. 1545-0092", font=font(SERIF, 48), fill=INK_SOFT)
    d.text((2830, 310), "2025", font=font(SANS_B, 150), fill=INK)

    d.rectangle([150, 620, 1900, 700], fill=(206, 203, 196))
    d.text((200, 632), "Part I     Information About the Estate or Trust",
           font=font(SERIF_B, 62), fill=INK)

    rows = [
        ("A", "Estate's or trust's employer identification number", "86-3114027"),
        ("B", "Estate's or trust's name", "THE NIGHTINGALE IRREVOCABLE TRUST"),
        ("C", "Fiduciary's name, address, city, state, and ZIP code",
         "WEIL & ARMANTE LLP, 1120 AVENUE OF THE AMERICAS, NEW YORK NY 10036"),
    ]
    y = 740
    for tag, label, val in rows:
        d.text((200, y), tag, font=font(SERIF_B, 56), fill=INK)
        d.text((270, y), label, font=font(SERIF, 54), fill=INK_SOFT)
        d.text((275, y + 78), val, font=font(MONO_B, 64), fill=INK)
        d.line([200, y + 172, W - 200, y + 172], fill=INK_SOFT, width=3)
        y += 212

    d.rectangle([150, y + 20, 1900, y + 100], fill=(206, 203, 196))
    d.text((200, y + 32), "Part II     Information About the Beneficiary",
           font=font(SERIF_B, 62), fill=INK)
    y += 140
    for tag, label, val in [
        ("E", "Beneficiary's identifying number", "XXX-XX-4190"),
        ("F", "Beneficiary's name, address, city, state, and ZIP code",
         "KOVACH, ELENA M.   41-17 48TH AVE APT 2R, SUNNYSIDE NY 11104"),
    ]:
        d.text((200, y), tag, font=font(SERIF_B, 56), fill=INK)
        d.text((270, y), label, font=font(SERIF, 54), fill=INK_SOFT)
        d.text((275, y + 78), val, font=font(MONO_B, 64), fill=INK)
        d.line([200, y + 172, W - 200, y + 172], fill=INK_SOFT, width=3)
        y += 212

    d.rectangle([2500, y + 30, 2566, y + 96], outline=INK, width=5)
    d.text((2600, y + 36), "Final K-1", font=font(SERIF, 58), fill=INK)
    d.rectangle([2980, y + 30, 3046, y + 96], outline=INK, width=5)
    d.text((3080, y + 36), "Amended K-1", font=font(SERIF, 58), fill=INK)
    return photographic(im, focus_y=0.47, angle=1.2)


# ------------------------------------------------- shared ledger renderer
# A ledger row only means anything with DATE and AMOUNT both in frame, so these
# shots never crop in: closeness comes from type size and row count instead.
ROW_TOP = 610



def _pen_ellipse(d: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int) -> None:
    """A ballpoint loop: two overshooting passes with jitter, not a vector oval."""
    import math
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0) / 2, (y1 - y0) / 2
    for pas, (dx, dy, wd) in enumerate(((0, 0, 7), (9, 6, 5))):
        pts = []
        # overshoot past a full turn so the stroke closes past where it started
        for k in range(0, 76):
            t = (k / 72) * 2 * math.pi - 0.35
            j = 1 + random.uniform(-0.022, 0.022)
            pts.append((cx + dx + rx * j * math.cos(t),
                        cy + dy + ry * j * math.sin(t) * (1 + 0.05 * math.sin(t * 3))))
        d.line(pts, fill=(38, 56, 148), width=wd, joint="curve")


def ledger_page(rows: list[tuple[str, str, str]], *, title: str, scale: float = 1.0,
                highlight: int | None = None, focus_row: int | None = None,
                angle: float = 1.0) -> Image.Image:
    rh = int(106 * scale)
    fs = int(62 * scale)
    im = paper(W, H)
    d = ImageDraw.Draw(im)
    d.text((240, 190), title, font=font(SANS_B, 76), fill=INK)
    d.text((240, 300), "THE NIGHTINGALE IRREVOCABLE TRUST   /   KOVACH LEGACY HOLDINGS LLC",
           font=font(SERIF, 54), fill=INK_SOFT)
    fs_probe = font(MONO, fs)
    desc_x = int(240 + d.textlength("00/00/0000", font=fs_probe) + fs * 1.1)
    d.line([240, 420, W - 240, 420], fill=INK, width=4)
    d.text((240, 450), "DATE", font=font(MONO_B, 54), fill=INK_SOFT)
    d.text((desc_x, 450), "DESCRIPTION", font=font(MONO_B, 54), fill=INK_SOFT)
    d.text((3180, 450), "AMOUNT", font=font(MONO_B, 54), fill=INK_SOFT)
    d.line([240, 540, W - 240, 540], fill=INK, width=4)

    fnt, fnt_b = font(MONO, fs), font(MONO_B, fs)
    y = ROW_TOP
    for i, (date, desc, amt) in enumerate(rows):
        if i % 2 == 1:
            d.rectangle([240, y - 14, W - 240, y + rh - 20], fill=(228, 226, 219))
        d.text((240, y), date, font=fnt, fill=INK)
        d.text((desc_x, y), desc, font=fnt, fill=INK)
        w = d.textlength(amt, font=fnt_b)
        d.text((W - 300 - w, y), amt, font=fnt_b, fill=INK)
        if highlight == i:
            _pen_ellipse(d, 190, y - 40, W - 240, y + rh - 4)
        y += rh

    fy = 0.5 if focus_row is None else (ROW_TOP + focus_row * rh + rh / 2) / H
    return photographic(im, focus_y=fy, band=0.20, angle=angle)


def _recurring(months: list[tuple[str, str]], *, short: bool = False
               ) -> list[tuple[str, str, str]]:
    out = []
    for m, yr in months:
        out += [
            (f"{m}/01/{yr}", "RENT  - 37-28 82ND ST 4C", "2,150.00"),
            (f"{m}/01/{yr}", "RETAINER - R. SANTOS INV", "1,200.00"),
            (f"{m}/01/{yr}", "WIRELESS - ACCT ...4471", "14.00"),
        ]
        if not short:
            out.append((f"{m}/01/{yr}", "ARCHIVE  - GENOMIC TIER 2", "29.00"),)
    return out


def f02() -> Image.Image:
    """The hook. Big type, few rows, and the last date is yesterday."""
    rows = [
        ("08/14/2026", "ACH DEBIT", "1,200.00"),
        ("09/01/2026", "ACH DEBIT", "2,150.00"),
        ("09/01/2026", "ACH DEBIT", "14.00"),
        ("09/30/2026", "ACH DEBIT", "29.00"),
        ("10/02/2026", "ACH DEBIT", "1,850.00"),
    ]
    return ledger_page(rows, title="DISBURSEMENT LEDGER  -  PAGE 14 OF 14",
                       scale=2.6, focus_row=4, angle=0.8)


def f06() -> Image.Image:
    """A column that simply never stops. Density is the point; keep it small."""
    rows = _recurring([("09", "2026"), ("08", "2026"), ("07", "2026"),
                       ("06", "2026")])
    return ledger_page(rows, title="RECURRING DISBURSEMENTS  -  STANDING INSTRUCTIONS",
                       scale=1.0, focus_row=7, angle=1.3)


def f07() -> Image.Image:
    rows = [
        ("09/01/2026", "RETAINER - R. SANTOS INV", "1,200.00"),
        ("09/01/2026", "RENT - 37-28 82ND ST 4C", "2,150.00"),
        ("",           "  JACKSON HEIGHTS NY 11372", ""),
        ("09/01/2026", "WIRELESS - ACCT ...4471", "14.00"),
        ("09/01/2026", "ARCHIVE  - GENOMIC TIER 2", "29.00"),
        ("09/08/2026", "TRUSTEE FEE - WEIL & ARMANTE", "875.00"),
        ("09/15/2026", "INSURANCE - UNIT 4C CONTENTS", "61.40"),
        ("09/22/2026", "UTILITY  - CON ED ...8820", "48.17"),
    ]
    return ledger_page(rows, title="DISBURSEMENT LEDGER  -  SEPTEMBER 2026",
                       scale=1.7, highlight=1, focus_row=1, angle=0.6)


if __name__ == "__main__":
    GEN.mkdir(parents=True, exist_ok=True)
    for name, fn in [("f01", f01), ("f02", f02), ("f06", f06), ("f07", f07)]:
        out = GEN / f"{name}.png"
        fn().save(out)
        print(f"[docs] wrote {out}")
