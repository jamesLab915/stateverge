"""Shared chart frame: pixel canvas, theme, header/footer, data-type badges, DRAFT stamp, export.

Every template builds a ChartSpec from the DB, the spec is validated, then drawn on a pixel
canvas (origin bottom-left, units = output pixels) and exported to SVG + PNG.
"""
from __future__ import annotations

import textwrap
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

from ..config import BRAND, SLOGAN  # noqa: E402
from ..db import utc_now  # noqa: E402
from ..validate import Gate, check_labels  # noqa: E402

ASPECTS = {"16x9": (1920, 1080), "9x16": (1080, 1920)}

# ---- theme
BG = "#060B18"
BG_TOP = "#0B1530"
PANEL = "#0E1830"
PANEL_EDGE = "#22335C"
GRID = "#1C2A4A"
INK = "#EEF3FF"
INK_2 = "#AAB8D8"
INK_MUTED = "#6F7FA6"
DEM = "#3B82F6"
DEM_SOFT = "#1E3F7A"
REP = "#EF4444"
REP_SOFT = "#7A2230"
IND = "#A855F7"
GRAY = "#8B95A7"
VACANT = "#3A4560"
NO_RACE = "#131D36"
RATING_COLORS = {
    "solid_d": "#1D4ED8", "likely_d": "#3B82F6", "lean_d": "#93C5FD", "tossup": "#C9CED8",
    "lean_r": "#FCA5A5", "likely_r": "#EF4444", "solid_r": "#B91C1C",
}
PARTY_COLORS = {"D": DEM, "R": REP, "I": IND, "L": "#EAB308", "G": "#22C55E", "OTH": GRAY, "VACANT": VACANT,
                "UNKNOWN": GRAY}
PARTY_NAMES = {"D": "Democrats", "R": "Republicans", "I": "Independents", "VACANT": "Vacant", "UNKNOWN": "Unverified",
               "L": "Libertarian", "G": "Green", "OTH": "Other"}
BADGE_COLORS = {
    "OFFICIAL": ("#0F766E", INK), "UNOFFICIAL": ("#B45309", INK), "POLLING": ("#0369A1", INK),
    "FORECAST": ("#6D28D9", INK), "HISTORICAL": ("#475569", INK),
}

_FAMILY = [f for f in ("Avenir Next", "Helvetica Neue", "Arial") if any(x.name == f for x in font_manager.fontManager.ttflist)]
_NUM_FAMILY = [f for f in ("DIN Alternate", "Avenir Next", "Arial") if any(x.name == f for x in font_manager.fontManager.ttflist)]
plt.rcParams["font.family"] = (_FAMILY or []) + ["DejaVu Sans"]
plt.rcParams["svg.fonttype"] = "none"


@dataclass
class ChartSpec:
    template: str                       # e.g. '01_national_scoreboard'
    slug: str                           # file stem part, e.g. 'us_2026'
    title: str
    subtitle: str
    data_types: list[str]               # labels shown on the image
    content_kinds: set[str]             # what the image contains (validated against labels)
    sources: list[dict]                 # rows from `sources`
    updated: str                        # newest data timestamp (UTC ISO)
    payload: dict
    gate: Gate = field(default_factory=Gate)
    notes: list[str] = field(default_factory=list)

    def validate(self, allow_unverified: bool) -> None:
        check_labels(set(self.data_types), self.content_kinds)
        if self.gate.draft and not allow_unverified:
            from ..validate import ValidationError
            raise ValidationError(["unverified data in image (use --allow-unverified for a DRAFT render): "
                                   + ", ".join(self.gate.summary())])


def fetch_sources(conn, source_ids) -> list[dict]:
    ids = sorted({s for s in source_ids if s})
    if not ids:
        return []
    q = f"SELECT * FROM sources WHERE source_id IN ({','.join('?' * len(ids))})"
    return [dict(r) for r in conn.execute(q, ids)]


def newest(*timestamps) -> str:
    ts = [t for t in timestamps if t]
    return max(ts) if ts else utc_now()


# ---------------------------------------------------------------- canvas

class Canvas:
    def __init__(self, aspect: str):
        self.aspect = aspect
        self.W, self.H = ASPECTS[aspect]
        self.portrait = self.H > self.W
        self.fig = plt.figure(figsize=(self.W / 100, self.H / 100), dpi=100, facecolor=BG)
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, self.W)
        self.ax.set_ylim(0, self.H)
        self.ax.axis("off")
        # subtle top glow band
        for i in range(24):
            a = 0.035 * (1 - i / 24)
            self.ax.add_patch(Rectangle((0, self.H - 18 * (i + 1)), self.W, 18, color=BG_TOP, alpha=a * 6, lw=0, zorder=0))

    # pixel → points for font sizes
    def text(self, x, y, s, size=24, color=INK, weight="normal", ha="left", va="baseline", num=False, **kw):
        fam = (_NUM_FAMILY if num else _FAMILY) + ["DejaVu Sans"]
        return self.ax.text(x, y, s, fontsize=size * 0.72, color=color, fontweight=weight, ha=ha, va=va,
                            family=fam, zorder=kw.pop("zorder", 5), **kw)

    def rect(self, x, y, w, h, color, radius=0, edge=None, lw=0, alpha=1.0, hatch=None, z=2):
        if radius:
            p = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={radius}", fc=color,
                               ec=edge or "none", lw=lw, alpha=alpha, zorder=z, hatch=hatch)
        else:
            p = Rectangle((x, y), w, h, fc=color, ec=edge or "none", lw=lw, alpha=alpha, zorder=z, hatch=hatch)
        self.ax.add_patch(p)
        return p

    def panel(self, x, y, w, h):
        self.rect(x, y, w, h, PANEL, radius=14, edge=PANEL_EDGE, lw=1.2, z=1)

    def inset(self, x, y, w, h):
        a = self.fig.add_axes([x / self.W, y / self.H, w / self.W, h / self.H])
        a.set_facecolor("none")
        for s in a.spines.values():
            s.set_visible(False)
        a.tick_params(colors=INK_2, labelsize=13, length=0)
        return a

    def badge(self, x, y, label, size=18, anchor="left"):
        bg, fg = BADGE_COLORS.get(label, (GRAY, INK))
        w = len(label) * size * 0.68 + 26
        x0 = x - w if anchor == "right" else x
        self.rect(x0, y, w, size + 16, bg, radius=6, z=6)
        self.text(x0 + w / 2, y + (size + 16) / 2, label, size=size, weight="bold", ha="center", va="center", zorder=7)
        return w

    def save(self, out_dir: Path, stem: str) -> list[Path]:
        out_dir.mkdir(parents=True, exist_ok=True)
        paths = [out_dir / f"{stem}.png", out_dir / f"{stem}.svg"]
        self.fig.savefig(paths[0], dpi=100, facecolor=BG)
        self.fig.savefig(paths[1], facecolor=BG)
        plt.close(self.fig)
        return paths


# ---------------------------------------------------------------- frame

HEADER_H = {"16x9": 196, "9x16": 222}
FOOTER_H = {"16x9": 92, "9x16": 150}
MARGIN = {"16x9": 56, "9x16": 44}


def draw_frame(c: Canvas, spec: ChartSpec) -> tuple[float, float, float, float]:
    """Draw header/footer and return the content box (x, y, w, h)."""
    m, hh, fh = MARGIN[c.aspect], HEADER_H[c.aspect], FOOTER_H[c.aspect]
    top = c.H - 66
    title_size = 52 if not c.portrait else 50
    title_lines = textwrap.wrap(spec.title, 30 if c.portrait else 52)[:2]
    hh += (len(title_lines) - 1) * (title_size + 6)      # header grows with a wrapped title
    # brand line
    c.text(m, top, "STATEVERGE", size=30, weight="bold")
    c.text(m + 196, top, "|  AMERICA VOTES", size=22, color=INK_2, weight="bold")
    # title + subtitle
    y = top - 62
    for ln in title_lines:
        c.text(m, y, ln, size=title_size, weight="bold")
        y -= title_size + 6
    c.text(m, y + 10, spec.subtitle, size=21, color=INK_2)
    # badges top-right (landscape) or under brand (portrait)
    bsize = 16 if c.portrait else 18
    bx = c.W - m
    for lab in reversed(spec.data_types):
        bx -= c.badge(bx, top - 14 if c.portrait else top - 18, lab, size=bsize, anchor="right") + 10
    # header rule
    c.rect(m, c.H - hh, c.W - 2 * m, 2, PANEL_EDGE, z=3)

    # footer
    c.rect(m, fh, c.W - 2 * m, 2, PANEL_EDGE, z=3)
    pubs = []
    for s in spec.sources:
        if s["publisher"] not in pubs:
            pubs.append(s["publisher"])
    src_txt = "SOURCE: " + " · ".join(pubs) if pubs else "SOURCE: —"
    upd = spec.updated.replace("T", " ").replace("Z", " UTC")
    wrap = 150 if not c.portrait else 78
    lines = textwrap.wrap(src_txt, wrap)[:3]
    fy = fh - 28
    for ln in lines:
        c.text(m, fy, ln, size=15, color=INK_2)
        fy -= 21
    c.text(m, fy - 2, f"DATA UPDATED {upd}   ·   LABELS: {' / '.join(spec.data_types)}", size=15, color=INK_MUTED)
    c.text(c.W - m, 22, SLOGAN, size=16, color=INK_MUTED, ha="right", weight="bold")

    if spec.gate.draft:
        draw_draft(c, spec)
    return m, fh + 24, c.W - 2 * m, c.H - hh - fh - 48


def draw_draft(c: Canvas, spec: ChartSpec) -> None:
    c.text(c.W / 2, c.H / 2, "DRAFT · UNVERIFIED DATA · NOT FOR PUBLICATION", size=58 if not c.portrait else 44,
           color="#F59E0B", weight="bold", ha="center", va="center", rotation=24 if not c.portrait else 52,
           alpha=0.22, zorder=50)
    reasons = "; ".join(spec.gate.summary())
    c.rect(0, c.H - 30, c.W, 30, "#78350F", z=40)
    c.text(c.W / 2, c.H - 15, f"DRAFT — pending human review: {reasons}"[:150], size=15, color="#FEF3C7",
           ha="center", va="center", weight="bold", zorder=41)


def stacked_bar(c: Canvas, x, y, w, h, segments, total, gap=3, label_min_px=34):
    """segments: list of (value, color, label|None, hatch|None). Values must sum to `total`."""
    s = sum(v for v, *_ in segments)
    assert s == total, f"bar segments sum {s} != {total}"
    cx = x
    for v, color, label, hatch in segments:
        if v <= 0:
            continue
        sw = w * v / total
        c.rect(cx, y, max(sw - gap, 1), h, color, z=3, hatch=hatch, edge=INK if hatch else None, lw=0)
        if label and sw >= label_min_px:
            c.text(cx + sw / 2 - gap / 2, y + h / 2, label, size=min(22, h * 0.55), weight="bold", ha="center",
                   va="center", num=True, zorder=6)
        cx += sw
    return x + w


def marker(c: Canvas, x, y, h, text, color=INK):
    """Threshold tick through a bar; label sits below the bar so it never hits headline numbers."""
    c.rect(x - 1.5, y - 8, 3, h + 16, color, z=8)
    c.text(x, y - 26, text, size=15, color=color, ha="center", weight="bold", zorder=8)


def fmt_margin(m: float | None) -> str:
    if m is None:
        return "—"
    if abs(m) < 0.005:
        return "EVEN"
    return f"{'D' if m > 0 else 'R'}+{abs(m):.1f}"


def short_name(name: str | None) -> str:
    if not name:
        return "Vacant"
    return name.split(",")[0].title() if "," in name else name
