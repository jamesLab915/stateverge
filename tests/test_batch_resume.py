"""Tests for render-batch limit, resume, and fail-fast."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agents.music_channel import RenderOpts, render_batch


class TestBatchResume(unittest.TestCase):
    def _cfg(self, tmp: str) -> dict:
        return {
            "music_dir": str(Path(tmp) / "music"),
            "output_dir": str(Path(tmp) / "out"),
            "review_queue_dir": str(Path(tmp) / "review"),
            "cache_dir": str(Path(tmp) / "cache"),
            "video_sources": [str(Path(tmp) / "videos")],
        }

    def _music_file(self, cfg: dict, name: str = "song_a.mp3") -> Path:
        root = Path(cfg["music_dir"])
        root.mkdir(parents=True, exist_ok=True)
        p = root / name
        p.write_bytes(b"fake")
        return p

    def test_limit_stops_after_n_songs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            self._music_file(cfg, "song_a.mp3")
            self._music_file(cfg, "song_b.mp3")
            self._music_file(cfg, "song_c.mp3")

            calls: list[int] = []

            def fake_render_one(*_a, **_kw):
                calls.append(1)
                return {"status": "rendered", "song_title": "T"}

            with mock.patch("agents.music_channel.render_one", side_effect=fake_render_one):
                results = render_batch(
                    cfg,
                    count=10,
                    limit=2,
                    opts=RenderOpts(),
                )
            self.assertEqual(len(calls), 2)
            self.assertEqual(len(results), 2)
            self.assertTrue(all(r.get("status") == "rendered" for r in results))

    def test_resume_skips_complete_packages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            self._music_file(cfg, "sv_light_signature_001.mp3")
            review_root = Path(cfg["review_queue_dir"])
            slug_dir = review_root / "sv_light_signature"
            slug_dir.mkdir(parents=True)
            (slug_dir / "final.mp4").write_bytes(b"v")
            (slug_dir / "thumbnail.jpg").write_bytes(b"j")
            (slug_dir / "youtube_metadata.json").write_text("{}", encoding="utf-8")
            (slug_dir / "render_report.json").write_text("{}", encoding="utf-8")

            with mock.patch("agents.music_channel.is_package_complete", return_value=True):
                results = render_batch(
                    cfg,
                    count=1,
                    resume=True,
                    opts=RenderOpts(review_queue=True),
                )
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0].get("status"), "blocked")
            self.assertEqual(results[0].get("reason"), "no_eligible_music")

    def test_fail_fast_stops_on_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            self._music_file(cfg)

            seq = [
                {"status": "failed", "reason": "qc"},
                {"status": "rendered"},
            ]

            with mock.patch("agents.music_channel.render_one", side_effect=seq):
                results = render_batch(
                    cfg,
                    count=5,
                    limit=5,
                    fail_fast=True,
                    opts=RenderOpts(),
                )
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["status"], "failed")

    def test_failed_writes_failed_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            music = self._music_file(cfg)

            def fake_render_one(_cfg, *, music_path=None, **_kw):
                return {
                    "status": "failed",
                    "music_file": str(music_path or music),
                    "song_title": "Fail Song",
                    "batch_error": "duration too short",
                    "failure_stage": "render",
                }

            with mock.patch("agents.music_channel.render_one", side_effect=fake_render_one):
                with mock.patch("agents.music_channel._pick_batch_music", return_value=None):
                    render_batch(cfg, count=1, opts=RenderOpts(review_queue=True))

            failed_path = Path(cfg["review_queue_dir"]) / "_failed.json"
            self.assertTrue(failed_path.is_file())
            data = json.loads(failed_path.read_text(encoding="utf-8"))
            self.assertEqual(len(data["failures"]), 1)


if __name__ == "__main__":
    unittest.main()
