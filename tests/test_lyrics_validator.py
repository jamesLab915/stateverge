"""Tests for lyrics_validator."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from agents.lyrics_validator import validate_lyrics_file


class TestLyricsValidator(unittest.TestCase):
    def test_valid_txt(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "song.txt"
            p.write_text("line one\nline two\nline three\n", encoding="utf-8")
            result = validate_lyrics_file(p)
            self.assertTrue(result["valid"])
            self.assertEqual(result["format"], "txt")
            self.assertGreaterEqual(result["line_count"], 2)

    def test_empty_file_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "empty.txt"
            p.write_text("", encoding="utf-8")
            result = validate_lyrics_file(p)
            self.assertFalse(result["valid"])
            self.assertIn("empty", " ".join(result["errors"]).lower())

    def test_single_line_invalid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "one.txt"
            p.write_text("only one line\n", encoding="utf-8")
            result = validate_lyrics_file(p)
            self.assertFalse(result["valid"])

    def test_missing_file(self) -> None:
        result = validate_lyrics_file(Path("/nonexistent/lyrics.txt"))
        self.assertFalse(result["valid"])


if __name__ == "__main__":
    unittest.main()
