"""01 NATIONAL SCOREBOARD — Senate / House / Governors + 2026 race map. DB-driven only."""
from __future__ import annotations

from ..config import HOUSE_CONTROL, HOUSE_SEATS, SENATE_SEATS
from ..validate import Gate, check_governor_totals, check_house_totals, check_senate_totals, validate_governors_db, \
    validate_house_db, validate_senate_db
from .base import (DEM, DEM_SOFT, GRAY, IND, INK, INK_2, INK_MUTED, PARTY_COLORS, RATING_COLORS, REP, REP_SOFT,
                   VACANT, Canvas, ChartSpec, draw_frame, fetch_sources, marker, newest, stacked_bar)
from .tilemap import draw_tilemap


def build(conn, cycle: int = 2026, allow_unverified: bool = False) -> ChartSpec:
    gate = Gate()
    sen = validate_senate_db(conn, cycle)
    house = validate_house_db(conn, cycle)
    gov = validate_governors_db(conn, cycle, verified_only=not allow_unverified)

    gate.require(sen["officeholders"], "senate officeholder")
    gate.require(sen["races"], "senate race")
    gate.require(house["holders"], "house officeholder")
    gate.require(house["races"], "house race")
    gate.require(gov["races"], "governor race")
    gov_holders = [gov["holders"][r["state_po"]] for r in gov["races"]]
    if allow_unverified:
        gate.require(gov_holders, "governor party")

    sen_up = {"D": 0, "R": 0, "I": 0}
    for r in sen["races"]:
        sen_up[r["incumbent_party"]] = sen_up.get(r["incumbent_party"], 0) + 1
    rated = [r for r in sen["races"] + house["races"] + gov["races"] if r["rating"]]
    kinds = {"officeholders"} | ({"rating"} if rated else set())
    labels = ["OFFICIAL"] + (["FORECAST"] if rated else [])

    srcs = {r["source_id"] for r in list(sen["officeholders"]) + list(house["holders"]) + gov_holders}
    srcs |= {r["source_id"] for r in sen["races"] + house["races"] + gov["races"]}
    srcs |= {r["rating_source_id"] for r in rated}
    sources = fetch_sources(conn, srcs)
    updated = newest(*[s["retrieved_at"] for s in sources])

    # map: which offices are on the ballot per state
    on_ballot: dict[str, list[str]] = {}
    for r in sen["races"]:
        on_ballot.setdefault(r["state_po"], []).append("SEN")
    for r in gov["races"]:
        on_ballot.setdefault(r["state_po"], []).append("GOV")
    sen_party = {r["state_po"]: r["incumbent_party"] for r in sen["races"]}
    sen_rating = {r["state_po"]: r["rating"] for r in sen["races"] if r["rating"]}

    payload = {
        "cycle": cycle,
        "senate": {"hold_d": sen["hold_d"], "hold_r": sen["hold_r"], "hold_i": sen["hold_i"],
                   "i_caucus": sen["i_caucus"], "up": sen["up"], "up_by_party": sen_up,
                   "specials": sum(1 for r in sen["races"] if r["election_type"] == "special"),
                   "now": _count(sen["officeholders"], "party"),
                   "i_caucus_all": _count([o for o in sen["officeholders"] if o["party"] == "I"], "caucus")},
        "house": {"composition": house["composition"], "n_races": len(house["races"]),
                  "i_caucus": _count([h for h in house["holders"] if h["party"] == "I"], "caucus"),
                  "as_of": max(h["as_of"] for h in house["holders"])},
        "governors": {"by_party": gov["by_incumbent_party"], "n_races": len(gov["races"]),
                      "party_status": sorted({h["verification_status"] for h in gov_holders})},
        "map": {"on_ballot": on_ballot, "sen_party": sen_party, "sen_rating": sen_rating},
        "rated_count": len(rated),
    }
    s = payload["senate"]
    check_senate_totals(s["hold_d"] + s["up_by_party"]["D"], s["hold_r"] + s["up_by_party"]["R"],
                        s["hold_i"] + s["up_by_party"].get("I", 0), 0, s["i_caucus_all"])
    check_house_totals(house["composition"])
    check_governor_totals(gov["by_incumbent_party"], len(gov["races"]), {r["office"] for r in gov["races"]})

    return ChartSpec(
        template="01_national_scoreboard", slug=f"us_{cycle}",
        title=f"{cycle} MIDTERMS: WHO HOLDS WHAT", subtitle=f"Seats held today and what is on the ballot Nov 3, {cycle}"
        + ("" if rated else " · no race ratings entered"),
        data_types=labels, content_kinds=kinds, sources=sources, updated=updated, payload=payload, gate=gate)


def _count(rows, key):
    out = {}
    for r in rows:
        k = r[key] or "UNKNOWN"
        out[k] = out.get(k, 0) + 1
    return out


def render(spec: ChartSpec, aspect: str, out_dir):
    c = Canvas(aspect)
    x, y, w, h = draw_frame(c, spec)
    p = spec.payload
    if c.portrait:
        ph = 250
        gap = 20
        boxes = [(x, y + h - (i + 1) * ph - i * gap, w, ph) for i in range(3)]
        map_box = (x, y, w, h - 3 * ph - 3 * gap)
    else:
        lw = w * 0.52
        gap = 20
        ph = (h - 2 * gap) / 3
        boxes = [(x, y + h - (i + 1) * ph - i * gap, lw, ph) for i in range(3)]
        map_box = (x + lw + 30, y, w - lw - 30, h)
    _senate(c, *boxes[0], p["senate"])
    _house(c, *boxes[1], p["house"])
    _governors(c, *boxes[2], p["governors"])
    _map(c, *map_box, p["map"])
    stem = f"{spec.template}_{spec.slug}_{aspect}"
    return c.save(out_dir, stem)


def _panel_head(c, x, y, w, h, title, seats_txt, tag):
    c.panel(x, y, w, h)
    c.text(x + 26, y + h - 46, title, size=30, weight="bold")
    c.text(x + 26 + len(title) * 21 + 18, y + h - 46, seats_txt, size=20, color=INK_2, weight="bold")
    c.text(x + w - 26, y + h - 44, tag, size=14, color=INK_MUTED, ha="right", weight="bold")


def _big(c, x, y, n, label, color, ha="left"):
    """Headline number with its label inline (label after the number, or before it when right-aligned)."""
    t = c.text(x, y, str(n), size=50, color=color, weight="bold", ha=ha, num=True)
    nw = len(str(n)) * 29
    lx = x + nw + 12 if ha == "left" else x - nw - 12
    c.text(lx, y + 4, label, size=16, color=color, weight="bold", ha=ha)
    return t


def _senate(c, x, y, w, h, s):
    _panel_head(c, x, y, w, h, "SENATE", f"{SENATE_SEATS} SEATS", "CURRENT SEATS · SENATE.GOV")
    now = s["now"]
    i_note = ", ".join(f"{n} caucus {k}" for k, n in s["i_caucus_all"].items())
    _big(c, x + 26, y + h - 100, now.get("D", 0), "DEMOCRATS", DEM)
    _big(c, x + 270, y + h - 100, now.get("I", 0), f"IND ({i_note})", IND)
    _big(c, x + w - 26, y + h - 100, now.get("R", 0), "REPUBLICANS", REP, ha="right")
    up = s["up_by_party"]
    by = y + 74
    segs = [(s["hold_d"], DEM, str(s["hold_d"]), None), (s["hold_i"], IND, str(s["hold_i"]), None),
            (up.get("D", 0), DEM_SOFT, f"{up.get('D', 0)} UP", None),
            (up.get("I", 0), IND, f"{up.get('I', 0)} UP", None),
            (up.get("R", 0), REP_SOFT, f"{up.get('R', 0)} UP", None), (s["hold_r"], REP, str(s["hold_r"]), None)]
    stacked_bar(c, x + 26, by, w - 52, 38, segs, SENATE_SEATS)
    marker(c, x + 26 + (w - 52) * 0.50, by, 38, "50")
    c.text(x + 26, y + 18, f"Not up: D {s['hold_d']} · I {s['hold_i']} · R {s['hold_r']}   |   Up in 2026: {s['up']} "
           f"seats ({up.get('D', 0)} D-held · {up.get('R', 0)} R-held, incl. {s['specials']} specials)", size=16, color=INK_2)


def _house(c, x, y, w, h, hs):
    comp = hs["composition"]
    _panel_head(c, x, y, w, h, "HOUSE", f"{HOUSE_SEATS} SEATS", f"CURRENT SEATS · CLERK {hs['as_of']}")
    _big(c, x + 26, y + h - 100, comp.get("D", 0), "DEMOCRATS", DEM)
    mid = []
    if comp.get("I"):
        mid.append(f"{comp['I']} IND (caucus {'/'.join(hs['i_caucus'])})")
    if comp.get("VACANT"):
        mid.append(f"{comp['VACANT']} VACANT")
    c.text(x + w / 2, y + h - 96, " · ".join(mid), size=17, color=INK_2, weight="bold", ha="center")
    _big(c, x + w - 26, y + h - 100, comp.get("R", 0), "REPUBLICANS", REP, ha="right")
    by = y + 74
    segs = [(comp.get("D", 0), DEM, str(comp.get("D", 0)), None), (comp.get("VACANT", 0), VACANT, None, None),
            (comp.get("UNKNOWN", 0), GRAY, None, None), (comp.get("I", 0), IND, None, None),
            (comp.get("R", 0), REP, str(comp.get("R", 0)), None)]
    stacked_bar(c, x + 26, by, w - 52, 38, segs, HOUSE_SEATS)
    marker(c, x + 26 + (w - 52) * HOUSE_CONTROL / HOUSE_SEATS, by, 38, f"{HOUSE_CONTROL} = control")
    c.text(x + 26, y + 18, f"All {hs['n_races']} seats on the ballot Nov 3 · {HOUSE_CONTROL} needed for a majority",
           size=16, color=INK_2)


def _governors(c, x, y, w, h, g):
    parts = g["by_party"]
    _panel_head(c, x, y, w, h, "GOVERNORS", f"{g['n_races']} RACES", "INCUMBENT PARTY OF SEATS UP")
    unknown = parts.get("UNKNOWN", 0)
    if unknown < g["n_races"]:      # never print "0 D-held" when the party data simply isn't verified
        _big(c, x + 26, y + h - 100, parts.get("D", 0), "D-HELD", DEM)
        _big(c, x + w - 26, y + h - 100, parts.get("R", 0), "R-HELD", REP, ha="right")
    if unknown:
        c.text(x + w / 2, y + h - 96, f"{unknown} · INCUMBENT PARTY PENDING VERIFICATION", size=18,
               color=INK_2, ha="center", weight="bold")
        seg_label = f"{unknown} RACES · PARTY PENDING REVIEW" if unknown == g["n_races"] else str(unknown)
    else:
        seg_label = None
    by = y + 74
    segs = [(parts.get("D", 0), DEM, str(parts.get("D", 0)), None), (parts.get("I", 0), IND, None, None),
            (parts.get("UNKNOWN", 0), "#4B5568", seg_label, None), (parts.get("R", 0), REP, str(parts.get("R", 0)), None)]
    stacked_bar(c, x + 26, by, w - 52, 38, segs, g["n_races"])
    c.text(x + 26, y + 18, f"Only the {g['n_races']} states electing a governor in 2026 · not combined with Congress",
           size=16, color=INK_2)


def _map(c, x, y, w, h, m):
    c.panel(x, y, w, h)
    c.text(x + 26, y + h - 46, "WHAT'S ON THE BALLOT", size=26, weight="bold")
    c.text(x + 26, y + h - 76, "Senate seat color = party holding it today (not a forecast)", size=15, color=INK_2)
    fills, sub = {}, {}
    for st, offices in m["on_ballot"].items():
        if st in m["sen_rating"]:
            fills[st] = RATING_COLORS[m["sen_rating"][st]]
        elif st in m["sen_party"]:
            fills[st] = {"D": DEM_SOFT, "R": REP_SOFT}.get(m["sen_party"][st], PARTY_COLORS.get(m["sen_party"][st]))
        else:
            fills[st] = "#26324F"
        sub[st] = "+".join(offices)
    legend_h = 96
    draw_tilemap(c, x + 18, y + legend_h, w - 36, h - legend_h - 96, fills, sub=sub)
    items = [(DEM_SOFT, "Senate seat held by D"), (REP_SOFT, "Senate seat held by R"),
             ("#26324F", "Governor race only"), ("#131D36", "No Senate or Gov race")]
    for i, (color, lab) in enumerate(items):
        lx = x + 26 + (i % 2) * (w - 52) / 2
        ly = y + 58 - (i // 2) * 34
        c.rect(lx, ly, 22, 22, color, radius=4, edge="#2A3B66", lw=1)
        c.text(lx + 32, ly + 5, lab, size=15, color=INK_2)
    c.text(x + w - 26, y + h - 46, "All states: House", size=14, color=INK_MUTED, ha="right", weight="bold")
