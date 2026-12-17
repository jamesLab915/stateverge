"""05 ELECTION NIGHT — race-by-race results tiles.

live mode:   races of a cycle/office + latest `results` rows (UNOFFICIAL until certified). Races with no
             results show AWAITING RESULTS — nothing is projected, and ratings are never shown here.
replay mode: a past presidential year from `historical_results` (HISTORICAL · OFFICIAL), closest states first.
"""
from __future__ import annotations

from ..validate import Gate, ValidationError
from .base import (DEM, GRID, INK, INK_2, INK_MUTED, PARTY_COLORS, REP, Canvas, ChartSpec, draw_frame,
                   fetch_sources, fmt_margin, newest, short_name)
from .queries import presidential_candidates

OFFICE = {"senate": "SENATE", "house": "HOUSE", "governor": "GOVERNOR"}


def build_live(conn, cycle: int = 2026, office: str = "senate", allow_unverified: bool = False) -> ChartSpec:
    races = conn.execute("SELECT * FROM races WHERE cycle_year=? AND office=? ORDER BY state_po, race_id",
                         (cycle, office)).fetchall()
    if not races:
        raise ValueError(f"no {cycle} {office} races")
    gate = Gate()
    gate.require(races, "race")
    tiles, srcs, statuses = [], {r["source_id"] for r in races}, set()
    reporting = 0
    for r in races:
        res = conn.execute(
            "SELECT x.*, c.name, c.party FROM results x JOIN candidates c USING (candidate_id) WHERE x.race_id=? "
            "AND x.reported_at = (SELECT MAX(reported_at) FROM results WHERE race_id=?) ORDER BY x.votes DESC",
            (r["race_id"], r["race_id"])).fetchall()
        tile = {"state": r["state_po"], "label": r["state_po"] + (" (S)" if r["election_type"] == "special" else ""),
                "incumbent": f"Inc. {(r['incumbent_name'] or 'Vacant').split()[-1]} ({r['incumbent_party'] or '?'})"}
        if res:
            gate.require(res, "result")
            reporting += 1
            st = {x["result_status"] for x in res}
            if len(st) != 1:
                raise ValidationError([f"{r['race_id']}: mixed result statuses"])
            statuses |= st
            total = sum(x["votes"] for x in res)
            called = [x for x in res if x["is_called_winner"]]
            if len(called) > 1:
                raise ValidationError([f"{r['race_id']}: more than one called winner"])
            tile.update({"rows": [{"name": short_name(x["name"]), "party": x["party"],
                                   "pct": 100 * x["votes"] / total if total else 0} for x in res[:2]],
                         "reporting": max(x["reporting_pct"] or 0 for x in res),
                         "called": called[0]["party"] if called else None})
            srcs |= {x["source_id"] for x in res} | {x["called_by_source_id"] for x in called}
        tiles.append(tile)
    labels = sorted({"UNOFFICIAL" if s == "unofficial" else "OFFICIAL" for s in statuses}) or ["UNOFFICIAL"]
    kinds = statuses
    sources = fetch_sources(conn, srcs)
    return ChartSpec(
        template="05_election_night", slug=f"{office}_{cycle}",
        title=f"ELECTION NIGHT {cycle} · {OFFICE[office]}",
        subtitle=f"{reporting} of {len(races)} races reporting · no projections · ratings are never shown as results",
        data_types=labels, content_kinds=kinds, sources=sources,
        updated=newest(*[s["retrieved_at"] for s in sources]), payload={"tiles": tiles, "mode": "live"}, gate=gate)


def build_replay(conn, year: int = 2024, n: int = 12, allow_unverified: bool = False) -> ChartSpec:
    states = [r["state_po"] for r in conn.execute(
        "SELECT state_po FROM historical_state_summary WHERE office='president' AND year=? "
        "ORDER BY ABS(margin_d_minus_r_pct) LIMIT ?", (year, n))]
    if not states:
        raise ValueError(f"no historical results for {year}")
    gate, tiles, srcs = Gate(), [], set()
    for st in states:
        rows = presidential_candidates(conn, year, st)
        gate.require(rows, "historical result")
        srcs |= {r["source_id"] for r in rows}
        total = rows[0]["total"]
        top = [r for r in rows if r["party_simplified"] in ("D", "R")][:2]
        winner = max(top, key=lambda r: r["votes"])
        tiles.append({"state": st, "label": st, "incumbent": None,
                      "rows": [{"name": short_name(r["candidate"]), "party": r["party_simplified"],
                                "pct": 100 * r["votes"] / total} for r in sorted(top, key=lambda r: -r["votes"])],
                      "reporting": 100.0, "called": winner["party_simplified"], "certified": True})
    sources = fetch_sources(conn, srcs)
    return ChartSpec(
        template="05_election_night", slug=f"replay_president_{year}",
        title=f"ELECTION NIGHT REPLAY · PRESIDENT {year}",
        subtitle=f"The {len(tiles)} closest states · final certified results (winner = certified statewide plurality)",
        data_types=["HISTORICAL", "OFFICIAL"], content_kinds={"historical", "certified"}, sources=sources,
        updated=newest(*[s["retrieved_at"] for s in sources]), payload={"tiles": tiles, "mode": "replay"}, gate=gate)


def render(spec: ChartSpec, aspect: str, out_dir):
    c = Canvas(aspect)
    x, y, w, h = draw_frame(c, spec)
    tiles = spec.payload["tiles"]
    n = len(tiles)
    cols = (4 if n <= 12 else 7) if not c.portrait else (3 if n <= 12 else 5)
    rows = -(-n // cols)
    gap = 14
    tw = (w - gap * (cols - 1)) / cols
    th = (h - gap * (rows - 1)) / rows
    for i, t in enumerate(tiles):
        col, row = i % cols, i // cols
        _tile(c, x + col * (tw + gap), y + h - (row + 1) * th - row * gap, tw, th, t)
    return c.save(out_dir, f"{spec.template}_{spec.slug}_{aspect}")


def _tile(c, x, y, w, h, t):
    c.panel(x, y, w, h)
    big = h > 150
    called = t.get("called")
    if called:
        c.rect(x, y + h - 8, w, 8, PARTY_COLORS.get(called), z=4)
    c.text(x + 16, y + h - (44 if big else 34), t["label"], size=30 if big else 22, weight="bold")
    if "rows" not in t:
        c.text(x + 16, y + h - (74 if big else 56), t["incumbent"] or "", size=14 if big else 12, color=INK_2)
        c.text(x + w / 2, y + h * 0.36, "AWAITING RESULTS", size=16 if big else 13, color=INK_MUTED, ha="center",
               weight="bold")
        return
    status = ("CERTIFIED" if t.get("certified") else (f"CALLED {called}" if called else "TOO EARLY"))
    c.text(x + w - 16, y + h - (40 if big else 32), status, size=13, color=INK_2, ha="right", weight="bold")
    ry = y + h - (88 if big else 62)
    step = (h - (110 if big else 78)) / 2
    for r in t["rows"]:
        col = PARTY_COLORS.get(r["party"], PARTY_COLORS["OTH"])
        c.text(x + 16, ry, f"{r['name']} ({r['party']})", size=16 if big else 12, color=INK)
        c.text(x + w - 16, ry, f"{r['pct']:.1f}%", size=22 if big else 15, weight="bold", ha="right", num=True)
        c.rect(x + 16, ry - 22, w - 32, 10, GRID, radius=3, z=3)
        c.rect(x + 16, ry - 22, max(3, (w - 32) * r["pct"] / 100), 10, col, radius=3, z=4)
        ry -= step
    if len(t["rows"]) == 2:
        d = next((r["pct"] for r in t["rows"] if r["party"] == "D"), None)
        rr = next((r["pct"] for r in t["rows"] if r["party"] == "R"), None)
        if d is not None and rr is not None:
            c.text(x + 16, y + 14, f"{fmt_margin(d - rr)} · {t['reporting']:.0f}% reporting", size=13, color=INK_MUTED)
