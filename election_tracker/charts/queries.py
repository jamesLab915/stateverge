"""Read helpers shared by templates. All numbers come from DB rows; nothing is computed from constants."""
from __future__ import annotations


def state_name(conn, po: str) -> str:
    if po == "US":
        return "United States"
    r = conn.execute("SELECT name FROM states WHERE state_po=?", (po,)).fetchone()
    if r is None:
        raise ValueError(f"unknown state {po}")
    return r["name"]


def presidential_series(conn, po: str, years=range(2000, 2025, 4)) -> list[dict]:
    """Per-year D/R/other/total/margin for a state, or the national sum (po='US')."""
    yrs = list(years)
    ph = ",".join("?" * len(yrs))
    if po == "US":
        rows = conn.execute(
            f"SELECT year, SUM(dem_votes) d, SUM(rep_votes) r, SUM(other_votes) o, SUM(total_votes) t, "
            f"MIN(verification_status) vs, MAX(source_id) source_id, MAX(last_updated) last_updated, COUNT(*) n "
            f"FROM historical_state_summary WHERE office='president' AND year IN ({ph}) GROUP BY year ORDER BY year",
            yrs).fetchall()
        bad = [r["year"] for r in rows if r["n"] != 51]
        if bad:
            raise ValueError(f"national sum incomplete for {bad}")
    else:
        rows = conn.execute(
            f"SELECT year, dem_votes d, rep_votes r, other_votes o, total_votes t, verification_status vs, "
            f"source_id, last_updated FROM historical_state_summary WHERE office='president' AND state_po=? "
            f"AND year IN ({ph}) ORDER BY year", [po, *yrs]).fetchall()
    out = []
    for r in rows:
        out.append({"year": r["year"], "d": r["d"], "r": r["r"], "o": r["o"], "t": r["t"],
                    "margin": 100.0 * (r["d"] - r["r"]) / r["t"], "verification_status": r["vs"],
                    "source_id": r["source_id"], "last_updated": r["last_updated"]})
    return out


def presidential_candidates(conn, year: int, po: str) -> list[dict]:
    """Candidate rows for one state-year, folding fusion lines into one row per candidate."""
    rows = conn.execute(
        "SELECT candidate, party_simplified, SUM(votes) votes, MAX(total_votes) total, "
        "MIN(verification_status) verification_status, MAX(source_id) source_id, MAX(last_updated) last_updated "
        "FROM historical_results WHERE office='president' AND year=? AND state_po=? "
        "GROUP BY COALESCE(candidate, '(unnamed)'), party_simplified ORDER BY votes DESC", (year, po)).fetchall()
    return [dict(r) for r in rows]
