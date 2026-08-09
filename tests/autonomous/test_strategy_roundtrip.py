"""Integration: REAL_YOUTUBE_DATA learning bumps strategy; next decide() reads it."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from stateverge.autonomous.db import AutonomousDB
from stateverge.autonomous.learning_cycle import run_learning_cycle
from stateverge.autonomous.strategy_brain import decide
from stateverge.autonomous.strategy_memory import StrategyMemory


class TestStrategyRoundtrip(unittest.TestCase):
    def test_real_data_bumps_and_decide_reads(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db = AutonomousDB(root / "t.db")
            mem = StrategyMemory(root / "strategy")
            old = mem.load()["strategy_version"]
            # seed REAL youtube videos with divergent classes/views
            for i, (title, views) in enumerate(
                [
                    ("POV NYC Night Drive #Shorts", 500),
                    ("POV NYC Night Drive Rain", 480),
                    ("Quiet NYC Night Drive", 450),
                    ("Manhattan Day Streets", 40),
                    ("Manhattan Day Avenue", 35),
                    ("Manhattan Day Walk", 30),
                    ("Ferry Crossing Calm", 20),
                    ("Ferry Crossing Day", 18),
                    ("Ferry Ambient", 15),
                ]
            ):
                vid = f"vid{i:03d}TEST"
                db.upsert_youtube_video(
                    youtube_video_id=vid,
                    asset_id=None,
                    title=title,
                    published_at="2026-07-01T00:00:00Z",
                    duration_sec=60,
                    privacy_status="public",
                    legacy_unlinked=True,
                    data_source="REAL_YOUTUBE_DATA",
                )
                db.record_analytics(
                    youtube_video_id=vid,
                    asset_id=None,
                    window="7d",
                    views=views,
                    ctr=None,
                    retention=None,
                    raw={"data_source": "REAL_YOUTUBE_DATA", "views": views},
                )
            learn = run_learning_cycle(db, mem, min_videos=8)
            self.assertTrue(learn["ok"])
            self.assertEqual(learn["data_source"], "REAL_YOUTUBE_DATA")
            self.assertTrue(learn["strategy_bumped"])
            new = mem.load()["strategy_version"]
            self.assertNotEqual(new, old)
            # next decision must carry new strategy_version
            dec = decide(
                asset={"path": "/tmp/fake.mp4", "duration_sec": 1200, "value_score": 80},
                probe_row={"path": "/tmp/fake.mp4", "duration_sec": 1200, "probe_ok": True, "hints": {}},
                strategy=mem.load(),
            )
            self.assertEqual(dec["strategy_version"], new)


if __name__ == "__main__":
    unittest.main()
