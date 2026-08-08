"""Unit tests for autonomous state machine + DB."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from stateverge.autonomous.db import AutonomousDB
from stateverge.autonomous.states import can_transition
from stateverge.autonomous.strategy_memory import StrategyMemory


class TestStates(unittest.TestCase):
    def test_legal(self):
        self.assertTrue(can_transition("DISCOVERED", "INGESTED"))
        self.assertTrue(can_transition("SELECTED", "EDIT_PLANNED"))
        self.assertFalse(can_transition("DISCOVERED", "UPLOADED"))


class TestDB(unittest.TestCase):
    def test_upsert_and_transition(self):
        with tempfile.TemporaryDirectory() as td:
            db = AutonomousDB(Path(td) / "t.db")
            self.assertTrue(db.upsert_discovered(asset_id="a1", path="/tmp/x.mp4", size_bytes=10))
            self.assertFalse(db.upsert_discovered(asset_id="a2", path="/tmp/x.mp4", size_bytes=10))
            db.transition("a1", "INGESTED")
            db.transition("a1", "ANALYZING")
            db.transition("a1", "ANALYZED", fields={"duration_sec": 100.0})
            row = db.get("a1")
            assert row
            self.assertEqual(row["status"], "ANALYZED")
            self.assertEqual(float(row["duration_sec"]), 100.0)


class TestStrategyMemory(unittest.TestCase):
    def test_bootstrap_and_bump(self):
        with tempfile.TemporaryDirectory() as td:
            mem = StrategyMemory(Path(td))
            v0 = mem.load()["strategy_version"]
            out = mem.bump_from_learning(n_outcomes=3, label_counts={"good": 1, "bad": 0, "meh": 2})
            self.assertIsNone(out)
            out2 = mem.bump_from_learning(n_outcomes=10, label_counts={"good": 7, "bad": 1, "meh": 2})
            self.assertIsNotNone(out2)
            self.assertNotEqual(out2, v0)


if __name__ == "__main__":
    unittest.main()
