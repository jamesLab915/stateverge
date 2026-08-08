"""Tests for understanding + experiments + performance."""

from __future__ import annotations

import random
import tempfile
import unittest
from pathlib import Path

from stateverge.autonomous.experiments import apply_assignment_to_decision, maybe_assign_experiment
from stateverge.autonomous.performance import learning_report, normalize_outcome
from stateverge.autonomous.strategy_memory import StrategyMemory
from stateverge.autonomous.understanding import understand_asset


class TestUnderstanding(unittest.TestCase):
    def test_jfk_route_hints(self):
        p = Path("/Volumes/SV_CACHE/DJI_素材库/jfk_van_wyck_night.mp4")
        u = understand_asset(p, {"hints": {"night": True}})
        labels = {x["label"] for x in u["locations"] + u["roads"] + u["time_of_day"]}
        self.assertIn("JFK", labels)
        self.assertIn("Van Wyck", labels)
        self.assertTrue(any(x["confidence"] < 1.0 for x in u["locations"]))


class TestExperiments(unittest.TestCase):
    def test_assign_and_apply(self):
        with tempfile.TemporaryDirectory() as td:
            mem = StrategyMemory(Path(td))
            rng = random.Random(1)
            # force exploration
            a = maybe_assign_experiment(
                memory=mem,
                content_class="night_manhattan",
                strategy={"exploration_rate": 1.0},
                rng=rng,
            )
            self.assertIsNotNone(a)
            d = apply_assignment_to_decision(
                {"title_family": "LOCATION_FIRST", "decision": {}},
                a,
            )
            self.assertEqual(d["experiment_id"], a["experiment_id"])
            self.assertIn(a["variable"], d)


class TestPerformance(unittest.TestCase):
    def test_normalize_unavailable(self):
        n = normalize_outcome({})
        self.assertEqual(n["reward_status"], "UNAVAILABLE")

    def test_learning_report_cold(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "o.jsonl"
            p.write_text('{"video_id":"x","label":"good","ctr":0.04,"retention":0.3,"views_7d":100}\n')
            r = learning_report(p)
            self.assertEqual(r["n_outcomes"], 1)
            self.assertEqual(r["level"], 1)


if __name__ == "__main__":
    unittest.main()
