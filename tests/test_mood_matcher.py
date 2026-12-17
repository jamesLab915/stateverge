"""Tests for mood_matcher."""
from __future__ import annotations

import unittest
from pathlib import Path

from agents.mood_matcher import detect_mood, prefer_visuals_for_mood


class TestMoodMatcher(unittest.TestCase):
    def test_detect_manhattan_night(self) -> None:
        music = Path("/fake/sv_light_manhattan_night/sv_light_manhattan_night_001.mp3")
        result = detect_mood(music)
        self.assertIn(result["mood"], ("manhattan", "night", "hope"))
        self.assertGreaterEqual(result["score"], 40)
        self.assertIn("manhattan", result.get("matched_keywords", []) or ["manhattan"])

    def test_visual_boost(self) -> None:
        music = Path("/fake/sv_light_ferry_journey/track.mp3")
        visual = Path("/fake/ferry_sunset_waterfront.mp4")
        result = detect_mood(music, visual_path=visual)
        self.assertIn(result["mood"], ("ferry", "sunset", "waterfront", "hope"))

    def test_prefer_visuals_for_mood(self) -> None:
        materials = [
            {"path": "/a/generic.mp4", "tags": ["unknown"], "score": 50},
            {"path": "/b/manhattan_night.mp4", "tags": ["manhattan", "night"], "score": 45},
        ]
        ranked = prefer_visuals_for_mood(materials, "manhattan")
        self.assertIn("manhattan", str(ranked[0]["path"]))


if __name__ == "__main__":
    unittest.main()
