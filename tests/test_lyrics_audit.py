"""Tests for lyrics_audit."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from agents.lyrics_audit import audit_music_dir, audit_song, run_lyrics_audit


class TestLyricsAudit(unittest.TestCase):
    def test_audit_song_with_and_without_lyrics(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mp3 = root / "song_a.mp3"
            mp3.write_bytes(b"fake")
            (root / "song_a.txt").write_text("line one\nline two\n", encoding="utf-8")
            mp3_b = root / "song_b.mp3"
            mp3_b.write_bytes(b"fake")

            a = audit_song(mp3)
            b = audit_song(mp3_b)
            self.assertTrue(a["has_lyrics"])
            self.assertEqual(a["lyrics_format"], "txt")
            self.assertFalse(b["has_lyrics"])

            report = audit_music_dir(root)
            self.assertEqual(report["total_songs"], 2)
            self.assertEqual(report["with_lyrics"], 1)
            self.assertEqual(report["without_lyrics"], 1)
            self.assertEqual(report["coverage_percent"], 50.0)

    def test_run_writes_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "only.mp3").write_bytes(b"x")
            out = root / "report.json"
            report = run_lyrics_audit(root, report_path=out, print_summary=False)
            self.assertTrue(out.is_file())
            data = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(data["total_songs"], 1)
            self.assertEqual(data["without_lyrics"], 1)


if __name__ == "__main__":
    unittest.main()
