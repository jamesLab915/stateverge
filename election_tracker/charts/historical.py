"""03 HISTORICAL SHIFT — presidential margin 2000–2024 for a state or the nation."""
from __future__ import annotations

from ..validate import Gate
from .base import (DEM, GRID, INK, INK_2, INK_MUTED, REP, Canvas, ChartSpec, draw_frame, fetch_sources, fmt_margin,
                   newest)
from .queries import presidential_series, state_name


def build(conn, state: str = "US", allow_unverified: bool = False) -> ChartSpec:
    series = presidential_series(conn, state)
    if len(series) < 2:
        raise ValueError(f"no historical presidential data for {state}; run import-historical first")
    gate = Gate()
    gate.require([{"verification_status": s["verification_status"], "source_id": s["source_id"],
                   "last_updated": s["last_updated"]} for s in series], "historical result")
    sources = fetch_sources(conn, {s["source_id"] for s in series})
    first, last = series[0], series[-1]
    shift = last["margin"] - first["margin"]
    name = state_name(conn, state)
    scope = "popular vote, sum of 50 states + DC" if state == "US" else "statewide popular vote"
    return ChartSpec(
        template="03_historical_shift", slug=state.lower(),
        title=f"{name.upper()}: {first['year']}–{last['year']} PRESIDENTIAL SHIFT",
        subtitle=f"Margin, Democrat minus Republican, % of total votes · {scope}",
        data_types=["HISTORICAL"], content_kinds={"historical"}, sources=sources,
        updated=newest(*[s["retrieved_at"] for s in sources]),
        payload={"state": state, "series": series, "shift": shift}, gate=gate)


def render(spec: ChartSpec, aspect: str, out_dir):
    c = Canvas(aspect)
    x, y, w, h = draw_frame(c, spec)
    p = spec.payload
    s = p["series"]
    if c.portrait:
        chart = (x, y + 600, w, h - 600)
        stats = (x, y, w, 576)
    else:
        chart = (x, y, w * 0.66, h)
        stats = (x + w * 0.66 + 30, y, w * 0.34 - 30, h)
    c.panel(*chart)
    c.panel(*stats)
    cx, cy, cw, ch = chart
    ax = c.inset(cx + 70, cy + 70, cw - 110, ch - 150)
    years = [r["year"] for r in s]
    margins = [r["margin"] for r in s]
    lim = max(5.0, max(abs(m) for m in margins) * 1.3)
    colors = [DEM if m > 0 else REP for m in margins]
    ax.bar(range(len(years)), margins, color=colors, width=0.62, zorder=3)
    ax.axhline(0, color=INK_2, lw=1.2, zorder=4)
    ax.set_ylim(-lim, lim)
    ax.set_xticks(range(len(years)), [str(y_) for y_ in years], fontsize=17 * 0.72 * 1.4, color=INK, fontweight="bold")
    ax.yaxis.set_major_formatter(lambda v, _: fmt_margin(v) if v else "0")
    ax.tick_params(axis="y", labelsize=13, colors=INK_MUTED)
    ax.grid(axis="y", color=GRID, lw=1, zorder=0)
    for i, m in enumerate(margins):
        off = lim * 0.04
        ax.text(i, m + (off if m > 0 else -off), fmt_margin(m), ha="center", va="bottom" if m > 0 else "top",
                color=INK, fontsize=15, fontweight="bold", zorder=5)
    c.text(cx + 26, cy + ch - 44, "MARGIN BY ELECTION", size=24, weight="bold")
    c.text(cx + cw - 26, cy + ch - 42, "▲ D ahead   ▼ R ahead", size=15, color=INK_2, ha="right")

    sx, sy, sw, sh = stats
    last, first = s[-1], s[0]
    c.text(sx + 26, sy + sh - 46, f"{last['year']} RESULT", size=22, weight="bold", color=INK_2)
    c.text(sx + 26, sy + sh - 120, fmt_margin(last["margin"]), size=72, weight="bold",
           color=DEM if last["margin"] > 0 else REP, num=True)
    rows = [("DEM", last["d"], DEM), ("REP", last["r"], REP), ("OTHER", last["o"], INK_2), ("TOTAL", last["t"], INK)]
    ry = sy + sh - 180
    for lab, v, col in rows:
        c.text(sx + 26, ry, lab, size=18, color=col, weight="bold")
        c.text(sx + sw - 26, ry, f"{v:,}", size=22, color=INK, ha="right", num=True, weight="bold")
        ry -= 38
    shift = p["shift"]
    c.text(sx + 26, ry - 30, f"SHIFT SINCE {first['year']}", size=18, color=INK_2, weight="bold")
    toward = "toward D" if shift > 0 else "toward R"
    c.text(sx + 26, ry - 90, f"{abs(shift):.1f} pts {toward}", size=40, weight="bold", color=DEM if shift > 0 else REP)
    c.text(sx + 26, ry - 126, f"{fmt_margin(first['margin'])} in {first['year']} → {fmt_margin(last['margin'])} in "
           f"{last['year']}", size=16, color=INK_2)
    return c.save(out_dir, f"{spec.template}_{spec.slug}_{aspect}")
