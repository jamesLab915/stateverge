import tempfile
import unittest
from pathlib import Path

from PIL import Image

from election_tracker import db
from election_tracker.cli import render_one
from election_tracker.tests.helpers import built_db_copy
from election_tracker.validate import (ValidationError, check_governor_totals, check_house_totals, check_labels,
                                       check_senate_totals, run_all, validate_senate_db)


class ArithmeticTests(unittest.TestCase):
    def test_senate_real_2026_split_passes(self):
        check_senate_totals(32, 31, 2, 35, {"D": 2})

    def test_senate_mockup_numbers_fail(self):
        # The reference mockup: 35 D + 47 R + 3 competitive = 85, not 100 (holdovers missing)
        with self.assertRaises(ValidationError):
            check_senate_totals(35, 47, 0, 3)

    def test_senate_independent_needs_caucus(self):
        with self.assertRaises(ValidationError):
            check_senate_totals(45, 53, 2, 0)

    def test_house_must_be_435(self):
        check_house_totals({"D": 214, "R": 218, "I": 1, "VACANT": 2})
        with self.assertRaises(ValidationError):
            check_house_totals({"D": 218, "R": 217, "TOSSUP": 17})      # mockup: 452
        with self.assertRaises(ValidationError):
            check_house_totals({"D": 200, "R": 200, "TOSSUP": 35}, control=217)

    def test_governors_must_match_race_count(self):
        check_governor_totals({"D": 18, "R": 18}, 36, {"governor"})
        with self.assertRaises(ValidationError):
            check_governor_totals({"D": 23, "R": 24}, 36)                # mockup: 47 > 36
        with self.assertRaises(ValidationError):
            check_governor_totals({"D": 18, "R": 18}, 36, {"governor", "senate"})

    def test_forecast_never_labeled_as_result(self):
        check_labels({"OFFICIAL", "FORECAST"}, {"officeholders", "rating"})
        with self.assertRaises(ValidationError):
            check_labels({"OFFICIAL"}, {"officeholders", "rating"})
        with self.assertRaises(ValidationError):
            check_labels({"OFFICIAL"}, {"unofficial"})                   # unofficial counts need UNOFFICIAL
        with self.assertRaises(ValidationError):
            check_labels({"FORECAST"}, {"historical"})                   # FORECAST label without forecast
        with self.assertRaises(ValidationError):
            check_labels(set(), {"historical"})
        with self.assertRaises(ValidationError):
            check_labels({"PROJECTED"}, {"historical"})


class DBValidationTests(unittest.TestCase):
    def setUp(self):
        self.conn = db.connect(built_db_copy())

    def test_seeded_db_passes(self):
        r = run_all(self.conn)
        s = r["senate"]
        self.assertEqual(s["hold_d"] + s["hold_r"] + s["hold_i"] + s["up"], 100)

    def test_missing_senator_fails(self):
        self.conn.execute("DELETE FROM officeholders WHERE office='senate' AND state_po='OH' AND senate_class=1")
        with self.assertRaises(ValidationError):
            validate_senate_db(self.conn, 2026)

    def test_duplicate_senate_race_fails(self):
        self.conn.execute("INSERT INTO races SELECT 'DUP', cycle_year, election_date, state_po, district, office, "
                          "senate_class, 'special', incumbent_name, incumbent_party, incumbent_running, race_status, "
                          "rating, rating_source_id, rating_as_of, source_id, last_updated, last_verified, "
                          "verification_status, notes FROM races WHERE race_id='2026-SEN-GA-C2'")
        with self.assertRaises(ValidationError):
            validate_senate_db(self.conn, 2026)

    def test_missing_house_race_fails(self):
        self.conn.execute("DELETE FROM races WHERE race_id='2026-HOU-TX-07'")
        with self.assertRaises(ValidationError):
            run_all(self.conn)

    def test_extra_governor_race_fails(self):
        self.conn.execute("UPDATE races SET office='governor', race_id='2026-GOV-XX' WHERE race_id='2026-SEN-KY-C2'")
        with self.assertRaises(ValidationError):
            run_all(self.conn)


class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = db.connect(built_db_copy())
        cls.out = Path(tempfile.mkdtemp())

    def _render(self, tpl, **kw):
        spec, paths = render_one(self.conn, tpl, self.out, ["16x9", "9x16"], **kw)
        pngs = [p for p in paths if p.suffix == ".png"]
        sizes = []
        for p in pngs:
            with Image.open(p) as im:
                sizes.append(im.size)
        self.assertEqual(sizes, [(1920, 1080), (1080, 1920)])
        self.assertTrue(spec.data_types and spec.sources and spec.updated)
        return spec

    def test_all_templates_render(self):
        self.assertFalse(self._render("national").gate.draft)
        self._render("state", state="MI")
        self._render("history", state="US")
        self._render("candidates", state="PA", year=2024)
        self._render("election-night", office="senate")
        self._render("election-night", year=2020)

    def test_unverified_blocks_unless_draft(self):
        from election_tracker.charts import national
        spec = national.build(self.conn, 2026, allow_unverified=True)
        self.assertTrue(spec.gate.draft)
        with self.assertRaises(ValidationError):
            spec.validate(allow_unverified=False)
        spec.validate(allow_unverified=True)

    def test_candidates_never_invented(self):
        with self.assertRaises(ValueError):
            render_one(self.conn, "candidates", self.out, ["16x9"], race_id="2026-SEN-GA-C2")


if __name__ == "__main__":
    unittest.main()
