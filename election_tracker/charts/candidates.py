"""04 CANDIDATE COMPARISON — candidates of one race.

Two data paths, both DB-only:
- race mode:      a `races` row → its `candidates` + latest `results` (OFFICIAL/UNOFFICIAL) or latest poll (POLLING)
- historical mode: (year, state) from `historical_results` (HISTORICAL)
"""
from __future__ import annotations

from ..validate import Gate, ValidationError
from .base import (GRID, INK, INK_2, INK_MUTED, PARTY_COLORS, PARTY_NAMES, Canvas, ChartSpec, draw_frame,
                   fetch_sources, fmt_margin, newest, short_name)
from .queries import presidential_candidates, state_name

MAX_ROWS = 4


def build_historical(conn, year: int, state: str, allow_unverified: bool = False) -> ChartSpec:
    rows = presidential_candidates(conn, year, state)
    if not rows:
        raise ValueError(f"no historical presidential rows for {year} {state}")
    gate = Gate()
    gate.require(rows, "historical result")
    total = rows[0]["total"]
    if sum(r["votes"] for r in rows) > total:
        raise ValidationError([f"{year} {state}: candidate votes exceed total"])
    top = rows[:MAX_ROWS - 1]
    rest = rows[MAX_ROWS - 1:]
    cands = [{"name": short_name(r["candidate"]), "party": r["party_simplified"], "votes": r["votes"],
              "pct": 100 * r["votes"] / total} for r in top]
    if rest:
        v = sum(r["votes"] for r in rest)
        cands.append({"name": f"All others ({len(rest)})", "party": "OTH", "votes": v, "pct": 100 * v / total})
    sources = fetch_sources(conn, {r["source_id"] for r in rows})
    d = next((c["pct"] for c in cands if c["party"] == "D"), 0)
    r_ = next((c["pct"] for c in cands if c["party"] == "R"), 0)
    return ChartSpec(
        template="04_candidate_comparison", slug=f"pres_{year}_{state.lower()}",
        title=f"{state_name(conn, state).upper()} · PRESIDENT {year}",
        subtitle=f"Certified statewide result · {total:,} total votes · margin {fmt_margin(d - r_)}",
        data_types=["HISTORICAL", "OFFICIAL"], content_kinds={"historical", "certified"}, sources=sources,
        updated=newest(*[s["retrieved_at"] for s in sources]),
        payload={"candidates": cands, "total": total, "basis": "votes", "status": "CERTIFIED"}, gate=gate)


def build_race(conn, race_id: str, allow_unverified: bool = False) -> ChartSpec:
    race = conn.execute("SELECT * FROM races WHERE race_id=?", (race_id,)).fetchone()
    if race is None:
        raise ValueError(f"unknown race {race_id}")
    cands = conn.execute("SELECT * FROM candidates WHERE race_id=? AND status != 'withdrawn'", (race_id,)).fetchall()
    if not cands:
        raise ValueError(f"{race_id}: no verified candidates in DB — nothing to compare (never invented)")
    gate = Gate()
    gate.require([race], "race")
    gate.require(cands, "candidate")
    res = conn.execute(
        "SELECT x.* FROM results x WHERE x.race_id=? AND x.reported_at = "
        "(SELECT MAX(reported_at) FROM results WHERE race_id=?)", (race_id, race_id)).fetchall()
    srcs = {race["source_id"]} | {c_["source_id"] for c_ in cands}
    if res:
        gate.require(res, "result")
        statuses = {r["result_status"] for r in res}
        if len(statuses) != 1:
            raise ValidationError([f"{race_id}: mixed result statuses {statuses} in one snapshot"])
        status = statuses.pop()
        label = "UNOFFICIAL" if status == "unofficial" else "OFFICIAL"
        total = sum(r["votes"] for r in res)
        by_c = {r["candidate_id"]: r for r in res}
        rows = [{"name": c_["name"], "party": c_["party"], "votes": by_c[c_["candidate_id"]]["votes"],
                 "pct": 100 * by_c[c_["candidate_id"]]["votes"] / total if total else 0}
                for c_ in cands if c_["candidate_id"] in by_c]
        kinds, basis = {status}, "votes"
        srcs |= {r["source_id"] for r in res}
        rep = max(r["reporting_pct"] or 0 for r in res)
        sub = f"{status.upper()} results · {rep:.0f}% reporting"
    else:
        poll = conn.execute("SELECT * FROM polls WHERE race_id=? ORDER BY field_end DESC LIMIT 1", (race_id,)).fetchone()
        if poll is None:
            raise ValueError(f"{race_id}: no results or polls in DB")
        pr = conn.execute("SELECT * FROM poll_results WHERE poll_id=?", (poll["poll_id"],)).fetchall()
        gate.require([poll], "poll")
        gate.require(pr, "poll result")
        total_pct = sum(p["pct"] for p in pr)
        if total_pct > 100.5:
            raise ValidationError([f"poll {poll['poll_id']}: shares sum to {total_pct:.1f}%"])
        party = {c_["candidate_id"]: c_["party"] for c_ in cands}
        rows = [{"name": p["label"], "party": party.get(p["candidate_id"], "OTH"), "votes": None, "pct": p["pct"]}
                for p in pr]
        label, kinds, basis, total = "POLLING", {"poll"}, "pct", None
        srcs |= {poll["source_id"]}
        moe = f"MoE ±{poll['margin_of_error']}" if poll["margin_of_error"] else "MoE not published"
        sub = (f"{poll['pollster']} · {poll['field_start']}–{poll['field_end']} · n={poll['sample_size'] or '?'} "
               f"{poll['population'] or ''} · {moe} · a poll is not a result")
    rows.sort(key=lambda r_: -r_["pct"])
    sources = fetch_sources(conn, srcs)
    office = {"senate": "U.S. SENATE", "house": "U.S. HOUSE", "governor": "GOVERNOR", "president": "PRESIDENT"}
    return ChartSpec(
        template="04_candidate_comparison", slug=race_id.lower(),
        title=f"{state_name(conn, race['state_po']).upper()} · {office[race['office']]} {race['cycle_year']}",
        subtitle=sub, data_types=[label], content_kinds=kinds, sources=sources,
        updated=newest(*[s["retrieved_at"] for s in sources], *[c_["last_updated"] for c_ in cands]),
        payload={"candidates": rows[:MAX_ROWS], "total": total, "basis": basis, "status": label}, gate=gate)


def render(spec: ChartSpec, aspect: str, out_dir):
    c = Canvas(aspect)
    x, y, w, h = draw_frame(c, spec)
    cands = spec.payload["candidates"]
    n = len(cands)
    gap = 22
    rh = min(230 if c.portrait else 190, (h - gap * (n - 1)) / n)
    top = y + h

    for i, cd in enumerate(cands):
        ry = top - (i + 1) * rh - i * gap
        c.panel(x, ry, w, rh)
        col = PARTY_COLORS.get(cd["party"], PARTY_COLORS["OTH"])
        c.rect(x, ry, 12, rh, col, z=4)
        c.text(x + 40, ry + rh - 58, cd["name"].upper(), size=36 if not c.portrait else 32, weight="bold")
        c.text(x + 40, ry + rh - 92, PARTY_NAMES.get(cd["party"], cd["party"]).upper().rstrip("S"), size=17,
               color=col, weight="bold")
        pct_txt = f"{cd['pct']:.1f}%"
        c.text(x + w - 30, ry + rh - 70, pct_txt, size=58, weight="bold", ha="right", num=True)
        if cd["votes"] is not None:
            c.text(x + w - 30, ry + rh - 104, f"{cd['votes']:,} votes", size=18, color=INK_2, ha="right")
        bw = w - 80
        c.rect(x + 40, ry + 26, bw, 26, GRID, radius=4, z=3)
        c.rect(x + 40, ry + 26, max(4, bw * cd["pct"] / 100), 26, col, radius=4, z=4)
    c.text(x + w, y - 6, "Bars are share of total votes (0–100%)" if spec.payload["basis"] == "votes"
           else "Bars are poll share (0–100%) · not a result", size=14, color=INK_MUTED, ha="right")
    return c.save(out_dir, f"{spec.template}_{spec.slug}_{aspect}")
