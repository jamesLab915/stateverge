"""Import state-level U.S. presidential results (2000–2024) from the MIT Election Data + Science Lab CSV.

Source: MIT Election Data and Science Lab, "U.S. President 1976–2024", Harvard Dataverse,
doi:10.7910/DVN/42MVDX (CC0 1.0). MEDSL compiles certified/official state returns; the per-state
official source list ships alongside as `sources-president.tab`.

Rows are stored candidate-by-candidate in `historical_results`; the `historical_state_summary` view
aggregates D / R / other / total / margin. Integrity checks hard-fail the import:
- every (year, state) has exactly one positive total and candidate votes do not exceed it;
- every year covers all 50 states + DC.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

from ..db import upsert, utc_now

PARTY_MAP = {"DEMOCRAT": "D", "REPUBLICAN": "R", "LIBERTARIAN": "L"}
YEARS = tuple(range(2000, 2025, 4))
# Ballot-accounting rows that are not votes for anyone. Excluded from candidate rows (the official
# `totalvotes` is kept as published). Mixed buckets such as "BLANK VOTE/SCATTERING" are kept as OTH.
NONVOTE_LABELS = {"OVERVOTES", "UNDERVOTES", "OVER VOTE", "UNDER VOTE", "BLANK VOTE", "BLANK VOTES",
                  "VOID VOTE", "VOID", "SPOILED"}


class ImportErrorMIT(RuntimeError):
    pass


def read_rows(csv_path: Path, years=YEARS, skipped: list | None = None) -> list[dict]:
    rows = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = {"year", "state_po", "office", "candidate", "party_detailed", "party_simplified", "writein",
                   "candidatevotes", "totalvotes"} - set(reader.fieldnames or [])
        if missing:
            raise ImportErrorMIT(f"CSV missing columns: {sorted(missing)}")
        for r in reader:
            year = int(r["year"])
            if year not in years or r["office"].strip() != "US PRESIDENT":
                continue
            votes = int(float(r["candidatevotes"] or 0))
            if (r["candidate"] or "").strip().upper() in NONVOTE_LABELS:
                if skipped is not None:
                    skipped.append((year, r["state_po"], r["candidate"].strip(), votes))
                continue
            rows.append({
                "year": year, "state_po": r["state_po"].strip(),
                "candidate": (r["candidate"] or "").strip() or None,
                "party_detailed": (r["party_detailed"] or "").strip() or None,
                "party_simplified": PARTY_MAP.get((r["party_simplified"] or "").strip(), "OTH"),
                "writein": 1 if (r["writein"] or "").strip().upper() == "TRUE" else 0,
                "votes": votes, "total_votes": int(float(r["totalvotes"])),
            })
    _apply_fusion(rows)
    return rows


def _apply_fusion(rows: list[dict]) -> None:
    """Fusion voting (e.g. NY, CT): a D/R nominee also appears on minor-party lines
    (Working Families, Conservative, ...). Credit those lines to the nominee's major party so
    D/R totals equal the candidate's certified total; `party_detailed` keeps the ballot line."""
    nominee = {}
    for r in rows:
        if r["party_simplified"] in ("D", "R") and r["candidate"]:
            nominee[(r["year"], r["state_po"], r["candidate"])] = r["party_simplified"]
    for r in rows:
        major = nominee.get((r["year"], r["state_po"], r["candidate"]))
        if major and r["party_simplified"] != major:
            r["party_simplified"] = major


def check_integrity(rows: list[dict], years=YEARS, expected_units: int = 51) -> None:
    groups = defaultdict(list)
    for r in rows:
        groups[(r["year"], r["state_po"])].append(r)
    for (year, st), g in groups.items():
        totals = {r["total_votes"] for r in g}
        if len(totals) != 1 or min(totals) <= 0:
            raise ImportErrorMIT(f"{year} {st}: inconsistent totals {totals}")
        if sum(r["votes"] for r in g) > totals.pop():
            raise ImportErrorMIT(f"{year} {st}: candidate votes exceed total")
    for y in years:
        n = len({st for (yy, st) in groups if yy == y})
        if n != expected_units:
            raise ImportErrorMIT(f"{y}: expected {expected_units} states+DC, found {n}")


def import_presidential(conn, csv_path: Path, source_id: str, years=YEARS, retrieved_at: str | None = None) -> int:
    rows = read_rows(csv_path, years)
    check_integrity(rows, years)
    # Re-import is idempotent: replace that source's rows for these years.
    conn.execute(f"DELETE FROM historical_results WHERE source_id = ? AND office='president' AND year IN "
                 f"({','.join('?' * len(years))})", (source_id, *years))
    now = utc_now()
    for r in rows:
        conn.execute(
            "INSERT INTO historical_results (year, office, state_po, district, candidate, party_detailed, "
            "party_simplified, writein, votes, total_votes, source_id, last_updated, last_verified, "
            "verification_status, notes) VALUES (?, 'president', ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'verified', ?)",
            (r["year"], r["state_po"], r["candidate"], r["party_detailed"], r["party_simplified"], r["writein"],
             r["votes"], r["total_votes"], source_id, now, retrieved_at or now,
             "MEDSL compilation of certified state returns"),
        )
    conn.commit()
    return len(rows)


def register_and_import(conn, snapshot_dir: Path) -> int:
    from ..seed.snapshot import register_snapshot_sources, load_manifest
    ids = register_snapshot_sources(conn, snapshot_dir, Path(snapshot_dir).name.replace("-", ""))
    fname = "mit_1976-2024-president.csv"
    return import_presidential(conn, Path(snapshot_dir) / fname, ids[fname],
                               retrieved_at=load_manifest(Path(snapshot_dir))[fname]["retrieved_at"])
