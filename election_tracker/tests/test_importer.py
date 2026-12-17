import csv
import tempfile
import unittest
from pathlib import Path

from election_tracker import db
from election_tracker.importers.presidential_mit import (ImportErrorMIT, check_integrity, import_presidential,
                                                         read_rows)
from election_tracker.tests.helpers import built_db_copy, memory_db

HEADER = ["year", "state", "state_po", "state_fips", "state_cen", "state_ic", "office", "candidate", "party_detailed",
          "writein", "candidatevotes", "totalvotes", "version", "notes", "party_simplified"]


def _csv(rows) -> Path:
    p = Path(tempfile.mkdtemp()) / "p.csv"
    with open(p, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        for year, st, cand, pdet, votes, total, psimp in rows:
            w.writerow([year, st, st, 1, 1, 1, "US PRESIDENT", cand, pdet, "FALSE", votes, total, 1, "", psimp])
    return p


class ParseTests(unittest.TestCase):
    def test_fusion_lines_credit_major_nominee(self):
        p = _csv([(2020, "NY", "BIDEN, JOSEPH R. JR", "DEMOCRAT", 100, 200, "DEMOCRAT"),
                  (2020, "NY", "BIDEN, JOSEPH R. JR", "WORKING FAMILIES", 20, 200, "OTHER"),
                  (2020, "NY", "TRUMP, DONALD J.", "REPUBLICAN", 70, 200, "REPUBLICAN"),
                  (2020, "NY", "TRUMP, DONALD J.", "CONSERVATIVE", 5, 200, "OTHER"),
                  (2020, "NY", "HAWKINS, HOWIE", "GREEN", 5, 200, "OTHER")])
        rows = read_rows(p, years=(2020,))
        d = sum(r["votes"] for r in rows if r["party_simplified"] == "D")
        r_ = sum(r["votes"] for r in rows if r["party_simplified"] == "R")
        self.assertEqual((d, r_), (120, 75))
        self.assertIn("WORKING FAMILIES", {r["party_detailed"] for r in rows if r["party_simplified"] == "D"})

    def test_nonvote_rows_skipped(self):
        p = _csv([(2024, "DC", "HARRIS, KAMALA D.", "DEMOCRAT", 90, 100, "DEMOCRAT"),
                  (2024, "DC", "TRUMP, DONALD J.", "REPUBLICAN", 10, 100, "REPUBLICAN"),
                  (2024, "DC", "OVERVOTES", "", 5, 100, "OTHER")])
        skipped = []
        rows = read_rows(p, years=(2024,), skipped=skipped)
        self.assertEqual(len(rows), 2)
        self.assertEqual(skipped[0][2], "OVERVOTES")
        check_integrity(rows, years=(2024,), expected_units=1)

    def test_votes_exceeding_total_fail(self):
        p = _csv([(2024, "XX", "A", "DEMOCRAT", 90, 100, "DEMOCRAT"), (2024, "XX", "B", "REPUBLICAN", 20, 100,
                                                                       "REPUBLICAN")])
        with self.assertRaises(ImportErrorMIT):
            check_integrity(read_rows(p, years=(2024,)), years=(2024,), expected_units=1)

    def test_missing_state_fails(self):
        p = _csv([(2024, "XX", "A", "DEMOCRAT", 1, 2, "DEMOCRAT")])
        with self.assertRaises(ImportErrorMIT):
            check_integrity(read_rows(p, years=(2024,)), years=(2024,))     # needs 51 units

    def test_missing_column_fails(self):
        p = Path(tempfile.mkdtemp()) / "bad.csv"
        p.write_text("year,state_po\n2024,PA\n")
        with self.assertRaises(ImportErrorMIT):
            read_rows(p)

    def test_reimport_is_idempotent(self):
        conn = memory_db()
        db.insert(conn, "states", {"state_po": "XX", "name": "X", "fips": "99", "census_region": "West", "is_state": 1,
                                   "house_seats_2020": 1, "source_id": "t", "last_updated": "x",
                                   "verification_status": "verified"})
        p = _csv([(2024, "XX", "A", "DEMOCRAT", 6, 10, "DEMOCRAT"), (2024, "XX", "B", "REPUBLICAN", 4, 10, "REPUBLICAN")])
        import election_tracker.importers.presidential_mit as m
        orig = m.check_integrity
        m.check_integrity = lambda rows, years: orig(rows, years, expected_units=1)
        try:
            import_presidential(conn, p, "t", years=(2024,))
            import_presidential(conn, p, "t", years=(2024,))
        finally:
            m.check_integrity = orig
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM historical_results").fetchone()[0], 2)
        s = conn.execute("SELECT * FROM historical_state_summary").fetchone()
        self.assertEqual((s["dem_votes"], s["rep_votes"], s["margin_d_minus_r_pct"]), (6, 4, 20.0))


class RealImportTests(unittest.TestCase):
    """Against the bundled MIT snapshot; spot-checked against certified totals."""

    @classmethod
    def setUpClass(cls):
        cls.conn = db.connect(built_db_copy())

    def summary(self, year, st):
        return self.conn.execute("SELECT * FROM historical_state_summary WHERE year=? AND state_po=?",
                                 (year, st)).fetchone()

    def test_all_years_all_units(self):
        rows = self.conn.execute("SELECT year, COUNT(*) FROM historical_state_summary GROUP BY year").fetchall()
        self.assertEqual({r[0]: r[1] for r in rows}, {y: 51 for y in range(2000, 2025, 4)})

    def test_known_certified_values(self):
        pa20 = self.summary(2020, "PA")
        self.assertEqual((pa20["dem_votes"], pa20["rep_votes"]), (3458229, 3377674))
        pa24 = self.summary(2024, "PA")
        self.assertEqual((pa24["dem_votes"], pa24["rep_votes"]), (3423042, 3543308))
        self.assertAlmostEqual(self.summary(2020, "GA")["margin_d_minus_r_pct"], 0.24, places=2)

    def test_dc_2024_excludes_overvotes(self):
        dc = self.summary(2024, "DC")
        self.assertEqual(dc["dem_votes"] + dc["rep_votes"] + dc["other_votes"], dc["total_votes"])


if __name__ == "__main__":
    unittest.main()
