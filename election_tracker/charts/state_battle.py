"""02 STATE BATTLE — one state's 2026 races (only those that actually exist) + presidential trend."""
from __future__ import annotations

from ..validate import Gate
from .base import (DEM, GRID, INK, INK_2, INK_MUTED, PARTY_COLORS, RATING_COLORS, REP, Canvas, ChartSpec,
                   draw_frame, fetch_sources, fmt_margin, newest)
from .queries import presidential_series, state_name

OFFICE_LABEL = {"senate": "U.S. SENATE", "governor": "GOVERNOR"}
RATING_LABEL = {"solid_d": "SOLID D", "likely_d": "LIKELY D", "lean_d": "LEAN D", "tossup": "TOSS-UP",
                "lean_r": "LEAN R", "likely_r": "LIKELY R", "solid_r": "SOLID R"}


def build(conn, state: str, cycle: int = 2026, allow_unverified: bool = False) -> ChartSpec:
    state = state.upper()
    name = state_name(conn, state)
    races = conn.execute("SELECT * FROM races WHERE state_po=? AND cycle_year=? ORDER BY office, race_id",
                         (state, cycle)).fetchall()
    if not races:
        raise ValueError(f"no {cycle} races for {state}")
    gate = Gate()
    gate.require(races, "race")
    holders = {h["office"]: h for h in conn.execute(
        "SELECT * FROM officeholders WHERE state_po=? AND office='governor'", (state,))}
    cards = []
    srcs = {r["source_id"] for r in races}
    rated = False
    for r in races:
        if r["office"] not in ("senate", "governor"):
            continue
        party = r["incumbent_party"]
        party_note = None
        if r["office"] == "governor" and party is None and "governor" in holders:
            h = holders["governor"]
            if h["verification_status"] == "verified" or allow_unverified:
                party = h["party"]
                gate.require([h], "governor party")
                srcs.add(h["source_id"])
            else:
                party_note = "party pending verification"
        cands = conn.execute("SELECT name, party, status, verification_status, source_id, last_updated FROM candidates "
                             "WHERE race_id=? AND status IN ('nominee','declared')", (r["race_id"],)).fetchall()
        cands = [c_ for c_ in cands if c_["verification_status"] == "verified" or allow_unverified]
        gate.require(cands, "candidate")
        srcs |= {c_["source_id"] for c_ in cands}
        if r["rating"]:
            rated = True
            srcs.add(r["rating_source_id"])
        cards.append({
            "office": OFFICE_LABEL[r["office"]],
            "kind": (f"CLASS {'I' * r['senate_class']} · " if r["senate_class"] else "") + r["election_type"].upper(),
            "incumbent": r["incumbent_name"] or "—", "party": party, "party_note": party_note,
            "running": r["incumbent_running"], "rating": r["rating"],
            "rating_src": r["rating_source_id"], "candidates": [dict(c_) for c_ in cands],
        })
    house = [r for r in races if r["office"] == "house"]
    house_parts = {}
    for r in house:
        house_parts[r["incumbent_party"] or "UNKNOWN"] = house_parts.get(r["incumbent_party"] or "UNKNOWN", 0) + 1
    series = presidential_series(conn, state)
    if series:
        gate.require([{"verification_status": s["verification_status"], "source_id": s["source_id"],
                       "last_updated": s["last_updated"]} for s in series], "historical result")
        srcs |= {s["source_id"] for s in series}
    sources = fetch_sources(conn, srcs)
    kinds = {"officeholders"} | ({"historical"} if series else set()) | ({"rating"} if rated else set())
    labels = ["OFFICIAL"] + (["FORECAST"] if rated else []) + (["HISTORICAL"] if series else [])
    offices = sorted({c_["office"] for c_ in cards})
    on_ballot = " · ".join(offices + [f"{len(house)} HOUSE SEAT{'S' if len(house) != 1 else ''}"])
    return ChartSpec(
        template="02_state_battle", slug=f"{state.lower()}_{cycle}", title=f"{name.upper()} {cycle} BATTLE",
        subtitle=f"On the ballot Nov 3: {on_ballot}", data_types=labels, content_kinds=kinds, sources=sources,
        updated=newest(*[s["retrieved_at"] for s in sources]),
        payload={"cards": cards, "house": house_parts, "house_seats": [r["incumbent_party"] for r in
                 sorted(house, key=lambda r_: r_["district"])], "series": series}, gate=gate)


def render(spec: ChartSpec, aspect: str, out_dir):
    c = Canvas(aspect)
    x, y, w, h = draw_frame(c, spec)
    p = spec.payload
    cards = p["cards"]
    gap = 20
    if c.portrait:
        hist_h = 460
        left = (x, y + hist_h + gap, w, h - hist_h - gap)
        hist = (x, y, w, hist_h)
    else:
        left = (x, y, w * 0.56, h)
        hist = (x + w * 0.56 + 26, y, w * 0.44 - 26, h)
    lx, ly, lw, lh = left
    n = len(cards) + 1
    ch = (lh - gap * (n - 1)) / n
    for i, cd in enumerate(cards):
        _race_card(c, lx, ly + lh - (i + 1) * ch - i * gap, lw, ch, cd)
    _house_card(c, lx, ly, lw, ch, p)
    _history(c, *hist, p["series"])
    return c.save(out_dir, f"{spec.template}_{spec.slug}_{aspect}")


def _race_card(c, x, y, w, h, cd):
    c.panel(x, y, w, h)
    col = PARTY_COLORS.get(cd["party"] or "UNKNOWN")
    c.rect(x, y, 10, h, col, z=4)
    c.text(x + 34, y + h - 44, cd["office"], size=26, weight="bold")
    c.text(x + 34 + len(cd["office"]) * 18 + 16, y + h - 44, cd["kind"], size=16, color=INK_2, weight="bold")
    party_txt = f"({cd['party']})" if cd["party"] else f"({cd['party_note']})"
    c.text(x + 34, y + h - 88, f"Incumbent: {cd['incumbent']} {party_txt}", size=21, color=INK)
    running = {1: "seeking re-election", 0: "not running"}.get(cd["running"], "re-election status not verified")
    c.text(x + 34, y + h - 118, running, size=16, color=INK_MUTED)
    # rating chip
    if cd["rating"]:
        lab, colr = RATING_LABEL[cd["rating"]], RATING_COLORS[cd["rating"]]
    else:
        lab, colr = "NOT RATED", "#33415F"
    cw = len(lab) * 12 + 30
    c.rect(x + w - 26 - cw, y + h - 56, cw, 34, colr, radius=6, z=5)
    c.text(x + w - 26 - cw / 2, y + h - 39, lab, size=16, weight="bold", ha="center", va="center",
           color="#0B1020" if cd["rating"] in ("lean_d", "lean_r", "tossup") else INK, zorder=6)
    c.text(x + w - 26, y + h - 76, "FORECAST" if cd["rating"] else "no rating source", size=13, color=INK_MUTED,
           ha="right")
    if cd["candidates"]:
        cx = x + 34
        for cand in cd["candidates"][:4]:
            t = f"{cand['name']} ({cand['party']})"
            c.rect(cx, y + 22, len(t) * 10 + 24, 32, PARTY_COLORS.get(cand["party"]), radius=6, z=4, alpha=0.85)
            c.text(cx + 12, y + 38, t, size=16, weight="bold", va="center")
            cx += len(t) * 10 + 36
    else:
        c.text(x + 34, y + 30, "Candidates: none verified in database yet", size=17, color=INK_MUTED)


def _house_card(c, x, y, w, h, p):
    c.panel(x, y, w, h)
    seats = p["house_seats"]
    c.text(x + 34, y + h - 44, "U.S. HOUSE", size=26, weight="bold")
    c.text(x + 34 + 180, y + h - 44, f"{len(seats)} SEAT{'S' if len(seats) != 1 else ''} · ALL ON BALLOT", size=16,
           color=INK_2, weight="bold")
    parts = p["house"]
    txt = " · ".join(f"{k} {v}" for k, v in sorted(parts.items(), key=lambda kv: -kv[1]))
    c.text(x + 34, y + h - 84, f"Current delegation: {txt}", size=20)
    n = len(seats)
    avail = w - 68
    sz = min(44, avail / max(n, 1) - 6)
    for i, pty in enumerate(seats):
        c.rect(x + 34 + i * (sz + 6), y + 30, sz, sz, PARTY_COLORS.get(pty or "UNKNOWN"), radius=4, z=4)
    c.text(x + w - 26, y + h - 40, "by district number, current holder", size=13, color=INK_MUTED, ha="right")


def _history(c, x, y, w, h, series):
    c.panel(x, y, w, h)
    c.text(x + 26, y + h - 44, "PRESIDENTIAL MARGIN", size=24, weight="bold")
    if not series:
        c.text(x + 26, y + h - 90, "No historical data imported", size=18, color=INK_MUTED)
        return
    c.text(x + 26, y + h - 74, f"{series[0]['year']}–{series[-1]['year']} · D minus R, % of votes", size=15, color=INK_2)
    last = series[-1]
    c.text(x + w - 26, y + h - 60, fmt_margin(last["margin"]), size=46, weight="bold", ha="right", num=True,
           color=DEM if last["margin"] > 0 else REP)
    c.text(x + w - 26, y + h - 84, f"in {last['year']}", size=14, color=INK_2, ha="right")
    ax = c.inset(x + 60, y + 50, w - 90, h - 190)
    m = [s["margin"] for s in series]
    lim = max(5.0, max(abs(v) for v in m) * 1.35)
    ax.bar(range(len(m)), m, color=[DEM if v > 0 else REP for v in m], width=0.6, zorder=3)
    ax.axhline(0, color=INK_2, lw=1)
    ax.set_ylim(-lim, lim)
    ax.set_yticks([])
    ax.set_xticks(range(len(m)), [str(s["year"]) for s in series], fontsize=12, color=INK)
    ax.grid(False)
    for i, v in enumerate(m):
        ax.text(i, v + (lim * 0.05 if v > 0 else -lim * 0.05), fmt_margin(v), ha="center",
                va="bottom" if v > 0 else "top", fontsize=11, color=INK, fontweight="bold")
