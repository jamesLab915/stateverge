"""Seed states, current officeholders and the 2026 race calendar from a raw snapshot.

Rules:
- Only facts present in an official snapshot (or corroborated per the verification policy) are
  stored as `verified`. Editorial values are stored as `needs_review` and never auto-verified.
- Unknown fields stay NULL and are recorded in `data_gaps`.
- Not every state has every race: Senate races come from Class II + listed specials, governor
  races from GOVERNOR_STATES_2026, House races from apportionment.
"""
from __future__ import annotations

import csv
import html
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from ..config import CYCLE_2026, DEFAULT_SNAPSHOT, GENERAL_ELECTION_2026
from ..db import flag_gap, upsert, utc_now
from .reference import (GOVERNOR_PARTY_PENDING, GOVERNOR_SENATE_OVERLAP_2026, GOVERNOR_STATES_2026,
                        SENATE_SPECIALS_2026, STATES, STATIC_SOURCES)
from .snapshot import load_manifest, register_snapshot_sources

STATE_POS = {s[0] for s in STATES}
NAME_TO_PO = {s[1]: s[0] for s in STATES}


class SeedError(RuntimeError):
    pass


def _audit(source_id: str, status: str, verified_at: str | None, notes: str | None = None) -> dict:
    return {"source_id": source_id, "last_updated": utc_now(),
            "last_verified": verified_at if status == "verified" else None,
            "verification_status": status, "notes": notes}


# ---------------------------------------------------------------- parsers (pure, unit-tested)

def parse_senators(xml_path: Path) -> list[dict]:
    root = ET.parse(xml_path).getroot()
    out = []
    for m in root.findall("member"):
        cls = {"Class I": 1, "Class II": 2, "Class III": 3}[m.findtext("class").strip()]
        out.append({
            "state_po": m.findtext("state").strip(), "senate_class": cls,
            "name": f"{m.findtext('first_name').strip()} {m.findtext('last_name').strip()}",
            "party": m.findtext("party").strip(), "bioguide_id": m.findtext("bioguide_id").strip(),
            "website": (m.findtext("website") or "").strip(),
        })
    return out


def parse_house(xml_path: Path) -> tuple[str, list[dict]]:
    root = ET.parse(xml_path).getroot()
    publish = root.get("publish-date")
    out = []
    for m in root.find("members").findall("member"):
        sd = m.findtext("statedistrict")
        st, num = sd[:2], int(sd[2:])
        if st not in STATE_POS or st == "DC":       # delegates (DC, territories) are non-voting
            continue
        mi = m.find("member-info")
        vacant = not (mi.findtext("lastname") or "").strip()
        out.append({
            "state_po": st, "district": num,
            "name": None if vacant else mi.findtext("official-name").strip(),
            "party": "VACANT" if vacant else mi.findtext("party").strip(),
            "caucus": None if vacant else (mi.findtext("caucus") or "").strip() or None,
            "bioguide_id": None if vacant else mi.findtext("bioguideID"),
        })
    return publish, out


def parse_nga(html_path: Path) -> dict[str, str]:
    text = html_path.read_text(encoding="utf-8", errors="replace")
    found = {}
    for state, name in re.findall(r'<small class="state">([^<]+)</small>\s*Gov\.\s*([^<]+?)\s*</div>', text):
        po = NAME_TO_PO.get(html.unescape(state).strip())
        if po:
            found[po] = html.unescape(name).strip()
    return found


def independents_caucus_d(dems_html: Path, senators: list[dict]) -> set[str]:
    """Bioguide IDs of independents whose official site appears on the Senate Democrats roster."""
    text = dems_html.read_text(encoding="utf-8", errors="replace").lower()
    hits = set()
    for s in senators:
        if s["party"] == "I":
            host = re.sub(r"^https?://(www\.)?", "", s["website"].lower()).split("/")[0]
            if host and host in text:
                hits.add(s["bioguide_id"])
    return hits


# ---------------------------------------------------------------- seeding

def seed(conn, snapshot_dir: Path = DEFAULT_SNAPSHOT) -> dict:
    snapshot_dir = Path(snapshot_dir)
    suffix = snapshot_dir.name.replace("-", "")
    manifest = load_manifest(snapshot_dir)
    src = register_snapshot_sources(conn, snapshot_dir, suffix)
    for s in STATIC_SOURCES:
        upsert(conn, "sources", {**s, "retrieved_at": None, "local_path": None, "sha256": None}, ["source_id"])
    at = {f: manifest[f]["retrieved_at"] for f in manifest}

    senators = parse_senators(snapshot_dir / "senate_senators_cfm.xml")
    house_asof, house = parse_house(snapshot_dir / "clerk_house_MemberData.xml")
    governors = parse_nga(snapshot_dir / "nga_governors.html")
    d_caucus = independents_caucus_d(snapshot_dir / "senate_democrats_members.html", senators)

    # ---- states (cross-checked)
    house_counts: dict[str, int] = {}
    for h in house:
        house_counts[h["state_po"]] = house_counts.get(h["state_po"], 0) + 1
    mit_fips = _mit_fips(snapshot_dir / "mit_1976-2024-president.csv")
    for po, name, fips, region, seats in STATES:
        if po != "DC" and house_counts.get(po) != seats:
            raise SeedError(f"{po}: apportionment {seats} != Clerk seat count {house_counts.get(po)}")
        if mit_fips.get(po) is not None and int(mit_fips[po]) != int(fips):
            raise SeedError(f"{po}: FIPS {fips} != MIT state_fips {mit_fips[po]}")
        upsert(conn, "states", {"state_po": po, "name": name, "fips": fips, "census_region": region,
                                "is_state": 0 if po == "DC" else 1, "house_seats_2020": seats,
                                **_audit("census_2020_apportionment", "verified", at["clerk_house_MemberData.xml"])},
               ["state_po"])

    # ---- Senate officeholders
    sen_src = src["senate_senators_cfm.xml"]
    for s in senators:
        caucus = s["party"] if s["party"] in ("D", "R") else ("D" if s["bioguide_id"] in d_caucus else None)
        note = None
        if s["party"] == "I":
            note = ("Independent; caucuses with Democrats per democrats.senate.gov/members" if caucus
                    else "Independent; caucus NOT verified")
        status = "verified" if caucus else "needs_review"
        upsert(conn, "officeholders", {
            "office": "senate", "state_po": s["state_po"], "district": None, "senate_class": s["senate_class"],
            "name": s["name"], "party": s["party"], "caucus": caucus or None, "bioguide_id": s["bioguide_id"],
            "as_of": at["senate_senators_cfm.xml"][:10],
            **_audit(sen_src, status, at["senate_senators_cfm.xml"], note)}, ["office", "state_po", "district", "senate_class"])
        if not caucus:
            flag_gap(conn, "officeholders", f"senate:{s['state_po']}:{s['senate_class']}", "caucus",
                     "Independent caucus not confirmed by an official roster")

    # ---- House officeholders
    h_src = src["clerk_house_MemberData.xml"]
    for h in house:
        note = "Seat vacant per Clerk" if h["party"] == "VACANT" else None
        upsert(conn, "officeholders", {
            "office": "house", "state_po": h["state_po"], "district": h["district"], "senate_class": None,
            "name": h["name"], "party": h["party"], "caucus": h["caucus"], "bioguide_id": h["bioguide_id"],
            "as_of": _clerk_date(house_asof), **_audit(h_src, "verified", at["clerk_house_MemberData.xml"], note)},
            ["office", "state_po", "district", "senate_class"])

    # ---- Governor officeholders (names: NGA; party: editorial, pending review)
    g_src = src["nga_governors.html"]
    missing_gov = sorted(STATE_POS - {"DC"} - set(governors))
    if missing_gov:
        raise SeedError(f"NGA snapshot missing governors for {missing_gov}")
    for po, name in governors.items():
        party = GOVERNOR_PARTY_PENDING.get(po)
        upsert(conn, "officeholders", {
            "office": "governor", "state_po": po, "district": None, "senate_class": None,
            "name": name, "party": party, "caucus": None, "bioguide_id": None,
            "as_of": at["nga_governors.html"][:10],
            **_audit(g_src, "needs_review" if party else "verified", at["nga_governors.html"],
                     "Name from NGA; party is an editorial entry pending verification" if party else
                     "Name from NGA; party not stored (no 2026 race, no verified source)")},
            ["office", "state_po", "district", "senate_class"])
        flag_gap(conn, "officeholders", f"governor:{po}", "party",
                 "NGA list does not publish party; verify against state official source")

    # ---- 2026 Senate races: all Class II seats + specials
    by_seat = {(s["state_po"], s["senate_class"]): s for s in senators}
    senate_races = [(s["state_po"], 2, "regular", None) for s in senators if s["senate_class"] == 2]
    senate_races += [(sp["state_po"], sp["senate_class"], "special", sp["notes"]) for sp in SENATE_SPECIALS_2026]
    for po, cls, etype, note in senate_races:
        inc = by_seat[(po, cls)]
        rid = f"2026-SEN-{po}-C{cls}" + ("-S" if etype == "special" else "")
        source_id = sen_src if etype == "regular" else "ballotpedia_2026_senate_specials"
        upsert(conn, "races", {
            "race_id": rid, "cycle_year": CYCLE_2026, "election_date": GENERAL_ELECTION_2026, "state_po": po,
            "district": None, "office": "senate", "senate_class": cls, "election_type": etype,
            "incumbent_name": inc["name"], "incumbent_party": inc["party"], "incumbent_running": None,
            "race_status": "scheduled", "rating": None, "rating_source_id": None, "rating_as_of": None,
            **_audit(source_id, "verified", at["senate_senators_cfm.xml"],
                     note or "Class II term expires 2027-01-03 (senate.gov class list)")}, ["race_id"])
        _race_gaps(conn, rid)

    # ---- 2026 House races: all 435 seats
    holders = {(h["state_po"], h["district"]): h for h in house}
    for po, _, _, _, seats in STATES:
        for d in ([0] if seats == 1 else range(1, seats + 1)):
            inc = holders[(po, d)]
            rid = f"2026-HOU-{po}-{'AL' if d == 0 else f'{d:02d}'}"
            upsert(conn, "races", {
                "race_id": rid, "cycle_year": CYCLE_2026, "election_date": GENERAL_ELECTION_2026, "state_po": po,
                "district": d, "office": "house", "senate_class": None, "election_type": "regular",
                "incumbent_name": inc["name"], "incumbent_party": inc["party"], "incumbent_running": None,
                "race_status": "scheduled", "rating": None, "rating_source_id": None, "rating_as_of": None,
                **_audit(h_src, "verified", at["clerk_house_MemberData.xml"],
                         "Incumbent = current holder of this district number (Clerk). District lines may have "
                         "changed by mid-decade redistricting; verify the 2026 map before matching.")}, ["race_id"])
            _race_gaps(conn, rid)

    # ---- 2026 governor races (cross-checked against Senate list)
    sen_states = {p for p, *_ in senate_races}
    overlap = len(set(GOVERNOR_STATES_2026) & sen_states)
    if len(GOVERNOR_STATES_2026) != 36 or overlap != GOVERNOR_SENATE_OVERLAP_2026:
        raise SeedError(f"governor list check failed: {len(GOVERNOR_STATES_2026)} states, overlap {overlap}")
    for po in GOVERNOR_STATES_2026:
        rid = f"2026-GOV-{po}"
        upsert(conn, "races", {
            "race_id": rid, "cycle_year": CYCLE_2026, "election_date": GENERAL_ELECTION_2026, "state_po": po,
            "district": None, "office": "governor", "senate_class": None, "election_type": "regular",
            "incumbent_name": governors[po], "incumbent_party": None, "incumbent_running": None,
            "race_status": "scheduled", "rating": None, "rating_source_id": None, "rating_as_of": None,
            **_audit("ballotpedia_2026_gov_senate_overlap", "verified", at["nga_governors.html"],
                     "36-state list from state term schedules; cross-checked: 26-state overlap with 2026 "
                     "Senate races matches Ballotpedia. Incumbent name from NGA.")}, ["race_id"])
        _race_gaps(conn, rid)
        flag_gap(conn, "races", rid, "incumbent_party", "Governor party pending verification (see officeholders)")

    conn.commit()
    return summary(conn)


def _race_gaps(conn, rid: str) -> None:
    flag_gap(conn, "races", rid, "incumbent_running", "Retirement/term-limit status not verified")
    flag_gap(conn, "races", rid, "rating", "No licensed/permitted rating source connected")
    flag_gap(conn, "races", rid, "candidates", "No verified nominee list entered")


def _clerk_date(s: str | None) -> str:
    from datetime import datetime
    try:
        return datetime.strptime(s, "%B %d, %Y").strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return utc_now()[:10]


def _mit_fips(csv_path: Path) -> dict[str, str]:
    if not csv_path.exists():
        return {}
    out = {}
    with open(csv_path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out.setdefault(r["state_po"], r["state_fips"])
    return out


def summary(conn) -> dict:
    q = lambda sql: conn.execute(sql).fetchone()[0]
    return {
        "states": q("SELECT COUNT(*) FROM states"),
        "senators": q("SELECT COUNT(*) FROM officeholders WHERE office='senate'"),
        "house_seats": q("SELECT COUNT(*) FROM officeholders WHERE office='house'"),
        "governors": q("SELECT COUNT(*) FROM officeholders WHERE office='governor'"),
        "races_senate_2026": q("SELECT COUNT(*) FROM races WHERE cycle_year=2026 AND office='senate'"),
        "races_house_2026": q("SELECT COUNT(*) FROM races WHERE cycle_year=2026 AND office='house'"),
        "races_governor_2026": q("SELECT COUNT(*) FROM races WHERE cycle_year=2026 AND office='governor'"),
        "open_gaps": q("SELECT COUNT(*) FROM data_gaps WHERE resolved_at IS NULL"),
    }
