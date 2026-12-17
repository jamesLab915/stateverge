"""Equal-area U.S. state tile grid (no shapefiles needed). (col, row) with row 0 at top."""
from __future__ import annotations

TILES = {
    "AK": (0, 0), "ME": (11, 0),
    "VT": (10, 1), "NH": (11, 1),
    "WA": (1, 2), "ID": (2, 2), "MT": (3, 2), "ND": (4, 2), "MN": (5, 2), "IL": (6, 2), "WI": (7, 2),
    "MI": (8, 2), "NY": (9, 2), "RI": (10, 2), "MA": (11, 2),
    "OR": (1, 3), "NV": (2, 3), "WY": (3, 3), "SD": (4, 3), "IA": (5, 3), "IN": (6, 3), "OH": (7, 3),
    "PA": (8, 3), "NJ": (9, 3), "CT": (10, 3),
    "CA": (1, 4), "UT": (2, 4), "CO": (3, 4), "NE": (4, 4), "MO": (5, 4), "KY": (6, 4), "WV": (7, 4),
    "VA": (8, 4), "MD": (9, 4), "DE": (10, 4),
    "AZ": (2, 5), "NM": (3, 5), "KS": (4, 5), "AR": (5, 5), "TN": (6, 5), "NC": (7, 5), "SC": (8, 5), "DC": (9, 5),
    "OK": (4, 6), "LA": (5, 6), "MS": (6, 6), "AL": (7, 6), "GA": (8, 6),
    "HI": (0, 7), "TX": (4, 7), "FL": (9, 7),
}
COLS, ROWS = 12, 8


def draw_tilemap(c, x, y, w, h, fills: dict, labels: dict | None = None, ink: dict | None = None,
                 sub: dict | None = None, default_fill="#131D36", include_dc=False):
    """fills: {state: color}; sub: {state: small text under the code}. Returns tile size."""
    from .base import INK, INK_MUTED
    size = min(w / COLS, h / ROWS)
    gap = max(3, size * 0.07)
    ox = x + (w - size * COLS) / 2
    oy = y + (h - size * ROWS) / 2
    for st, (col, row) in TILES.items():
        if st == "DC" and not include_dc:
            continue
        tx = ox + col * size
        ty = oy + (ROWS - 1 - row) * size
        color = fills.get(st, default_fill)
        c.rect(tx, ty, size - gap, size - gap, color, radius=size * 0.08, z=3,
               edge="#2A3B66" if st not in fills else None, lw=1 if st not in fills else 0)
        tcolor = (ink or {}).get(st, INK if st in fills else INK_MUTED)
        cy = ty + (size - gap) / 2
        if sub and sub.get(st):
            c.text(tx + (size - gap) / 2, cy + size * 0.1, (labels or {}).get(st, st), size=size * 0.30,
                   color=tcolor, weight="bold", ha="center", va="center", zorder=6)
            c.text(tx + (size - gap) / 2, cy - size * 0.2, sub[st], size=size * 0.155, color=tcolor,
                   ha="center", va="center", zorder=6, weight="bold")
        else:
            c.text(tx + (size - gap) / 2, cy, (labels or {}).get(st, st), size=size * 0.32, color=tcolor,
                   weight="bold", ha="center", va="center", zorder=6)
    return size
