"""Tests for youtube_packager."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from agents.youtube_packager import (
    build_review_package,
    generate_youtube_metadata,
    package_one,
    review_queue_root,
)


class TestYoutubePackager(unittest.TestCase):
    def _cfg(self, tmp: str) -> dict:
        return {
            "channel_name": "StateVerge Light",
            "tagline": "Music for Quiet Minds",
            "output_dir": str(Path(tmp) / "out"),
            "review_queue_dir": str(Path(tmp) / "review"),
            "cache_dir": str(Path(tmp) / "cache"),
        }

    def test_fallback_metadata_offline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            music = Path(tmp) / "sv_light_signature_001.mp3"
            music.write_bytes(b"fake")
            meta = generate_youtube_metadata(
                music_file=music,
                cfg=self._cfg(tmp),
                use_openai=False,
            )
            self.assertIn("youtube_title", meta)
            self.assertIn("youtube_description", meta)
            self.assertIsInstance(meta["youtube_tags"], list)
            self.assertEqual(meta["source"], "fallback")

    def test_dry_run_package_one(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            music = Path(tmp) / "hope_song.mp3"
            music.write_bytes(b"fake")
            (music.with_suffix(".txt")).write_text("lyric line\n", encoding="utf-8")
            res = package_one(
                music_file=music,
                cfg=self._cfg(tmp),
                use_openai=False,
                dry_run=True,
            )
            self.assertEqual(res["status"], "dry_run")
            self.assertIn("youtube_metadata", res)
            self.assertEqual(res["lyrics_status"], "present")

    def test_build_review_package_copies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            slug = "test_song"
            video = Path(tmp) / "video.mp4"
            video.write_bytes(b"video")
            thumb = Path(tmp) / "thumb.jpg"
            thumb.write_bytes(b"jpg")
            lyrics = Path(tmp) / "lyrics.txt"
            lyrics.write_text("hello\n", encoding="utf-8")

            plan = build_review_package(
                song_slug=slug,
                video_path=video,
                thumbnail_path=thumb,
                youtube_metadata={"youtube_title": "T"},
                render_report={"status": "rendered"},
                cfg=cfg,
                lyrics_path=lyrics,
                dry_run=False,
            )
            root = review_queue_root(cfg) / slug
            self.assertTrue((root / "final.mp4").is_file())
            self.assertTrue((root / "thumbnail.jpg").is_file())
            self.assertTrue((root / "youtube_metadata.json").is_file())
            self.assertTrue((root / "lyrics.txt").is_file())
            self.assertEqual(plan["status"], "packaged")


if __name__ == "__main__":
    unittest.main()
