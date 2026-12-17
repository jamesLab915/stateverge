import json
import sqlite3
import unittest

from election_tracker import db
from election_tracker.tests.helpers import AUDIT, built_db_copy, memory_db


def _state(conn, po="ZZ"):
    return db.insert(conn, "states", {"state_po": po, "name": f"Test {po}", "fips": po, "census_region": "West",
                                      "is_state": 1, "house_seats_2020": 1, **AUDIT})


def _race(conn, **kw):
    row = {"race_id": "R1", "cycle_year": 2026, "election_date": "2026-11-03", "state_po": "ZZ",
           "office": "senate", "senate_class": 2, "election_type": "regular", **AUDIT}
    row.update(kw)
    return db.insert(conn, "races", row)


class SchemaTests(unittest.TestCase):
    def setUp(self):
        self.conn = memory_db()
        _state(self.conn)

    def test_tables_exist(self):
        names = {r[0] for r in self.conn.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}
        for t in ("states", "races", "candidates", "polls", "poll_results", "results", "historical_results",
                  "events", "sources", "officeholders", "change_history", "data_gaps", "historical_state_summary"):
            self.assertIn(t, names)

    def test_every_data_table_has_provenance_columns(self):
        for t in db.TRACKED_TABLES:
            if t == "sources":
                continue
            cols = {r[1] for r in self.conn.execute(f"PRAGMA table_info({t})")}
            self.assertTrue({"source_id", "last_updated", "last_verified", "verification_status"} <= cols, t)

    def test_house_race_requires_district(self):
        with self.assertRaises(sqlite3.IntegrityError):
            _race(self.conn, race_id="H", office="house", senate_class=None, district=None)

    def test_rating_requires_rating_source(self):
        with self.assertRaises(sqlite3.IntegrityError):
            _race(self.conn, rating="tossup")

    def test_bad_office_and_status_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            _race(self.conn, office="mayor")
        with self.assertRaises(sqlite3.IntegrityError):
            _race(self.conn, race_id="R2", verification_status="probably")

    def test_called_winner_requires_calling_source(self):
        _race(self.conn)
        cid = db.insert(self.conn, "candidates", {"race_id": "R1", "name": "A", "party": "D", "status": "nominee",
                                                  **AUDIT})
        with self.assertRaises(sqlite3.IntegrityError):
            db.insert(self.conn, "results", {"race_id": "R1", "candidate_id": cid, "votes": 10, "reporting_pct": 50,
                                             "result_status": "unofficial", "is_called_winner": 1,
                                             "reported_at": "2026-11-03T23:00:00Z", **AUDIT})

    def test_poll_moe_and_pct_bounds(self):
        _race(self.conn)
        with self.assertRaises(sqlite3.IntegrityError):
            db.insert(self.conn, "polls", {"race_id": "R1", "pollster": "P", "field_start": "2026-10-02",
                                           "field_end": "2026-10-01", **AUDIT})


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.conn = memory_db()
        _state(self.conn)
        _race(self.conn, incumbent_name="Before")
        self.conn.commit()

    def _last(self):
        return self.conn.execute("SELECT * FROM change_history ORDER BY change_id DESC LIMIT 1").fetchone()

    def test_insert_logged(self):
        ch = self._last()
        self.assertEqual((ch["table_name"], ch["op"]), ("races", "INSERT"))
        self.assertEqual(json.loads(ch["new_row"])["incumbent_name"], "Before")

    def test_update_rollback(self):
        self.conn.execute("UPDATE races SET incumbent_name='After' WHERE race_id='R1'")
        ch = self._last()
        self.assertEqual(ch["op"], "UPDATE")
        db.rollback_change(self.conn, ch["change_id"])
        self.assertEqual(self.conn.execute("SELECT incumbent_name FROM races").fetchone()[0], "Before")
        self.assertEqual(self._last()["op"], "UPDATE")    # the rollback itself is audited

    def test_delete_rollback_restores_row(self):
        rid = self.conn.execute("SELECT rowid FROM races").fetchone()[0]
        self.conn.execute("DELETE FROM races")
        db.rollback_change(self.conn, self._last()["change_id"])
        row = self.conn.execute("SELECT rowid, * FROM races").fetchone()
        self.assertEqual((row["rowid"], row["incumbent_name"]), (rid, "Before"))

    def test_insert_rollback_deletes(self):
        db.rollback_change(self.conn, self.conn.execute(
            "SELECT change_id FROM change_history WHERE table_name='races' AND op='INSERT'").fetchone()[0])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM races").fetchone()[0], 0)

    def test_upsert_unchanged_does_not_log(self):
        before = self.conn.execute("SELECT COUNT(*) FROM change_history").fetchone()[0]
        row = dict(self.conn.execute("SELECT * FROM races").fetchone())
        db.upsert(self.conn, "races", row, ["race_id"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM change_history").fetchone()[0], before)

    def test_mark_verified(self):
        self.conn.execute("UPDATE races SET verification_status='needs_review'")
        rid = self.conn.execute("SELECT rowid FROM races").fetchone()[0]
        db.mark_verified(self.conn, "races", rid, "editor")
        r = self.conn.execute("SELECT * FROM races").fetchone()
        self.assertEqual(r["verification_status"], "verified")
        self.assertIn("verified by editor", r["notes"])


class SeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = db.connect(built_db_copy())

    def q(self, sql):
        return self.conn.execute(sql).fetchone()[0]

    def test_counts(self):
        self.assertEqual(self.q("SELECT COUNT(*) FROM states"), 51)
        self.assertEqual(self.q("SELECT COUNT(*) FROM states WHERE is_state=1"), 50)
        self.assertEqual(self.q("SELECT SUM(house_seats_2020) FROM states"), 435)
        self.assertEqual(self.q("SELECT COUNT(*) FROM races WHERE cycle_year=2026 AND office='senate'"), 35)
        self.assertEqual(self.q("SELECT COUNT(*) FROM races WHERE cycle_year=2026 AND office='house'"), 435)
        self.assertEqual(self.q("SELECT COUNT(*) FROM races WHERE cycle_year=2026 AND office='governor'"), 36)

    def test_not_every_state_has_every_race(self):
        self.assertEqual(self.q("SELECT COUNT(DISTINCT state_po) FROM races WHERE office='senate'"), 35)
        # PA has no 2026 Senate race; GA has both Senate and Governor
        self.assertEqual(self.q("SELECT COUNT(*) FROM races WHERE office='senate' AND state_po='PA'"), 0)
        self.assertEqual(self.q("SELECT COUNT(*) FROM races WHERE state_po='GA' AND office IN ('senate','governor')"), 2)
        self.assertEqual(self.q("SELECT COUNT(*) FROM races WHERE state_po='DC'"), 0)

    def test_specials_are_class_three(self):
        rows = self.conn.execute("SELECT state_po, senate_class FROM races WHERE election_type='special'").fetchall()
        self.assertEqual(sorted(tuple(r) for r in rows), [("FL", 3), ("OH", 3)])

    def test_nothing_invented(self):
        for t in ("candidates", "polls", "poll_results", "results", "events"):
            self.assertEqual(self.q(f"SELECT COUNT(*) FROM {t}"), 0, t)
        self.assertEqual(self.q("SELECT COUNT(*) FROM races WHERE rating IS NOT NULL"), 0)
        self.assertEqual(self.q("SELECT COUNT(*) FROM races WHERE incumbent_running IS NOT NULL"), 0)

    def test_unknowns_flagged(self):
        self.assertEqual(self.q("SELECT COUNT(*) FROM data_gaps WHERE field='rating'"), 35 + 435 + 36)
        self.assertEqual(self.q("SELECT COUNT(*) FROM data_gaps WHERE field='incumbent_party'"), 36)

    def test_editorial_values_never_verified(self):
        self.assertEqual(self.q("SELECT COUNT(*) FROM officeholders WHERE office='governor' AND party IS NOT NULL "
                                "AND verification_status='verified'"), 0)

    def test_every_row_has_registered_source(self):
        for t in ("states", "officeholders", "races", "historical_results"):
            self.assertEqual(self.q(f"SELECT COUNT(*) FROM {t} x LEFT JOIN sources s USING (source_id) "
                                    f"WHERE s.source_id IS NULL"), 0, t)
        self.assertEqual(self.q("SELECT COUNT(*) FROM sources WHERE license_note IS NULL OR license_note=''"), 0)

    def test_independents_have_caucus(self):
        self.assertEqual(self.q("SELECT COUNT(*) FROM officeholders WHERE party='I' AND caucus IS NULL"), 0)


if __name__ == "__main__":
    unittest.main()
