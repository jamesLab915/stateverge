"""Pre-render validation. Anything impossible hard-fails (raises ValidationError).

These checks run before every render and in `python -m election_tracker validate`.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .config import DATA_TYPES, HOUSE_CONTROL, HOUSE_SEATS, SENATE_SEATS
from .seed.reference import GOVERNOR_STATES_2026


class ValidationError(Exception):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("; ".join(problems))


def _fail_if(problems: list[str]) -> None:
    if problems:
        raise ValidationError(problems)


# ------------------------------------------------------------------ pure arithmetic checks

def check_senate_totals(d: int, r: int, i: int, undecided: int, i_caucus: dict[str, int] | None = None) -> None:
    """D + R + I + undecided/up must be exactly 100 (holdovers included). Independents need a caucus note."""
    problems = []
    if min(d, r, i, undecided) < 0:
        problems.append(f"Senate: negative count (D={d}, R={r}, I={i}, undecided={undecided})")
    total = d + r + i + undecided
    if total != SENATE_SEATS:
        problems.append(f"Senate: D {d} + R {r} + I {i} + undecided {undecided} = {total}, must be {SENATE_SEATS} "
                        f"(holdover seats not up must be included)")
    if i and (i_caucus is None or sum(i_caucus.values()) != i):
        problems.append(f"Senate: {i} independent(s) without a caucus note")
    _fail_if(problems)


def check_house_totals(parts: dict[str, int], control: int = HOUSE_CONTROL) -> None:
    problems = []
    if any(v < 0 for v in parts.values()):
        problems.append(f"House: negative count {parts}")
    total = sum(parts.values())
    if total != HOUSE_SEATS:
        problems.append(f"House: {parts} sums to {total}, must be {HOUSE_SEATS}")
    if control != HOUSE_SEATS // 2 + 1:
        problems.append(f"House: control threshold {control} != {HOUSE_SEATS // 2 + 1}")
    _fail_if(problems)


def check_governor_totals(parts: dict[str, int], n_races: int, offices: set[str] | None = None) -> None:
    problems = []
    total = sum(parts.values())
    if total != n_races:
        problems.append(f"Governors: {parts} sums to {total}, must equal the {n_races} governor races")
    if offices and offices != {"governor"}:
        problems.append(f"Governors panel mixes offices {sorted(offices)} — never combine with Congress")
    _fail_if(problems)


# Which data-type label each kind of content requires.
KIND_TO_LABEL = {
    "officeholders": "OFFICIAL", "certified": "OFFICIAL", "official": "OFFICIAL", "unofficial": "UNOFFICIAL",
    "poll": "POLLING", "rating": "FORECAST", "forecast": "FORECAST", "historical": "HISTORICAL",
}


def check_labels(declared: set[str], content_kinds: set[str]) -> None:
    """Every content kind on the image must carry its label; forecasts never pass as results."""
    problems = []
    unknown = declared - set(DATA_TYPES)
    if unknown:
        problems.append(f"Unknown data-type label(s) {sorted(unknown)}")
    if not declared:
        problems.append("Image has no data-type label")
    for k in content_kinds:
        need = KIND_TO_LABEL.get(k)
        if need is None:
            problems.append(f"Unknown content kind {k!r}")
        elif need not in declared:
            problems.append(f"Content {k!r} requires label {need}")
    has_results = content_kinds & {"certified", "official", "unofficial"}
    has_forecast = content_kinds & {"rating", "forecast", "poll"}
    if "FORECAST" in declared and not (content_kinds & {"rating", "forecast"}):
        problems.append("FORECAST label without forecast content")
    if has_results and has_forecast and not {"FORECAST", "POLLING"} & declared:
        problems.append("Forecast/poll content mixed into results without its own label")
    _fail_if(problems)


# ------------------------------------------------------------------ DB-level checks

@dataclass
class Gate:
    """Collects unverified rows used by a render. Publishable only if empty."""
    reasons: list[str] = field(default_factory=list)

    def require(self, rows, what: str) -> None:
        for r in rows:
            if r["verification_status"] != "verified":
                self.reasons.append(f"{what}: {r['verification_status']}")
            if not r["source_id"] or not r["last_updated"]:
                raise ValidationError([f"{what}: row without source_id/last_updated"])

    @property
    def draft(self) -> bool:
        return bool(self.reasons)

    def summary(self) -> list[str]:
        from collections import Counter
        return [f"{n}× {k}" for k, n in Counter(self.reasons).items()]


def validate_senate_db(conn, cycle: int) -> dict:
    sen = conn.execute("SELECT * FROM officeholders WHERE office='senate'").fetchall()
    problems = []
    if len(sen) != SENATE_SEATS:
        problems.append(f"Senate officeholders: {len(sen)} rows, must be {SENATE_SEATS}")
    per_state = {}
    for s in sen:
        per_state.setdefault(s["state_po"], set()).add(s["senate_class"])
    bad = [st for st, c in per_state.items() if len(c) != 2]
    if bad or len(per_state) != 50:
        problems.append(f"Senate: each of 50 states needs 2 seats in distinct classes (bad: {bad}, states={len(per_state)})")
    races = conn.execute("SELECT * FROM races WHERE office='senate' AND cycle_year=?", (cycle,)).fetchall()
    seats = {(s["state_po"], s["senate_class"]): s for s in sen}
    up = set()
    for r in races:
        k = (r["state_po"], r["senate_class"])
        if k not in seats:
            problems.append(f"{r['race_id']}: no such seat")
        if k in up:
            problems.append(f"{r['race_id']}: seat already has a {cycle} race")
        up.add(k)
    _fail_if(problems)
    hold = [s for k, s in seats.items() if k not in up]
    d = sum(1 for s in hold if s["party"] == "D")
    r_ = sum(1 for s in hold if s["party"] == "R")
    i = sum(1 for s in hold if s["party"] == "I")
    i_caucus = {}
    for s in hold:
        if s["party"] == "I" and s["caucus"]:
            i_caucus[s["caucus"]] = i_caucus.get(s["caucus"], 0) + 1
    other = len(hold) - d - r_ - i
    if other:
        raise ValidationError([f"Senate holdovers: {other} seat(s) with unknown/vacant party"])
    check_senate_totals(d, r_, i, len(up), i_caucus)
    return {"hold_d": d, "hold_r": r_, "hold_i": i, "i_caucus": i_caucus, "up": len(up),
            "officeholders": sen, "races": races}


def validate_house_db(conn, cycle: int) -> dict:
    races = conn.execute("SELECT * FROM races WHERE office='house' AND cycle_year=?", (cycle,)).fetchall()
    holders = conn.execute("SELECT * FROM officeholders WHERE office='house'").fetchall()
    problems = []
    if len(races) != HOUSE_SEATS:
        problems.append(f"House {cycle}: {len(races)} races, must be {HOUSE_SEATS}")
    if len(holders) != HOUSE_SEATS:
        problems.append(f"House officeholders: {len(holders)}, must be {HOUSE_SEATS} (vacancies included)")
    appt = {r["state_po"]: r["house_seats_2020"] for r in conn.execute("SELECT * FROM states")}
    count = {}
    for r in races:
        count[r["state_po"]] = count.get(r["state_po"], 0) + 1
    for st, n in appt.items():
        if count.get(st, 0) != n:
            problems.append(f"House {st}: {count.get(st, 0)} races vs apportionment {n}")
    _fail_if(problems)
    parts = {}
    for h in holders:
        key = h["party"] or "UNKNOWN"
        parts[key] = parts.get(key, 0) + 1
    check_house_totals(parts)
    return {"composition": parts, "holders": holders, "races": races}


def validate_governors_db(conn, cycle: int, verified_only: bool = False) -> dict:
    """verified_only: a holder party that is not verified counts as UNKNOWN (never shown as fact)."""
    races = conn.execute("SELECT * FROM races WHERE office='governor' AND cycle_year=?", (cycle,)).fetchall()
    expected = len(GOVERNOR_STATES_2026) if cycle == 2026 else None
    if expected is not None and len(races) != expected:
        raise ValidationError([f"Governors {cycle}: {len(races)} races, must be {expected}"])
    states = [r["state_po"] for r in races]
    if len(set(states)) != len(states):
        raise ValidationError(["Governors: duplicate state"])
    holders = {h["state_po"]: h for h in conn.execute("SELECT * FROM officeholders WHERE office='governor'")}
    parts = {}
    for r in races:
        p = holders.get(r["state_po"])
        ok = p is not None and p["party"] and (not verified_only or p["verification_status"] == "verified")
        key = p["party"] if ok else "UNKNOWN"
        parts[key] = parts.get(key, 0) + 1
    check_governor_totals(parts, len(races), {r["office"] for r in races})
    return {"by_incumbent_party": parts, "races": races, "holders": holders}


def validate_ratings_not_results(conn) -> None:
    """A race with a rating must not have results flagged as called from the rating source."""
    bad = conn.execute(
        "SELECT r.race_id FROM races r JOIN results x ON x.race_id = r.race_id "
        "WHERE x.is_called_winner = 1 AND x.called_by_source_id = r.rating_source_id").fetchall()
    _fail_if([f"{b['race_id']}: winner 'called' by a ratings source" for b in bad])


def validate_historical_db(conn) -> dict:
    rows = conn.execute("SELECT year, COUNT(*) n FROM historical_state_summary WHERE office='president' "
                        "GROUP BY year").fetchall()
    problems = [f"President {r['year']}: {r['n']} units, need 51" for r in rows if r["n"] != 51]
    over = conn.execute("SELECT year, state_po FROM historical_state_summary "
                        "WHERE dem_votes + rep_votes + other_votes > total_votes").fetchall()
    problems += [f"President {o['year']} {o['state_po']}: votes exceed total" for o in over]
    _fail_if(problems)
    return {r["year"]: r["n"] for r in rows}


def run_all(conn, cycle: int = 2026) -> dict:
    out = {
        "senate": validate_senate_db(conn, cycle),
        "house": validate_house_db(conn, cycle),
        "governors": validate_governors_db(conn, cycle, verified_only=True),
        "historical": validate_historical_db(conn),
    }
    validate_ratings_not_results(conn)
    return out
