"""Tests for review_audit."""
from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agents.review_audit import (
    CSV_COLUMNS,
    audit_package_dir,
    is_package_complete,
    record_failed_package,
    run_review_audit,
    write_review_sheet_csv,
)


class TestReviewAudit(unittest.TestCase):
    def _make_complete_package(self, root: Path, slug: str) -> Path:
        pkg = root / slug
        pkg.mkdir(parents=True)
        (pkg / "final.mp4").write_bytes(b"video")
        (pkg / "thumbnail.jpg").write_bytes(b"jpg")
        (pkg / "youtube_metadata.json").write_text(
            json.dumps({
                "youtube_title": "Test Song",
                "detected_mood": "hope",
                "lyrics_status": "present",
                "visual_mood_match_score": 42,
            }),
            encoding="utf-8",
        )
        (pkg / "render_report.json").write_text('{"status": "rendered"}', encoding="utf-8")
        (pkg / "lyrics.txt").write_text("line one\n", encoding="utf-8")
        return pkg

    def test_complete_package_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = self._make_complete_package(root, "hope_song")
            with mock.patch("agents.review_audit.probe_video_info") as probe:
                probe.return_value = {
                    "ok": True,
                    "duration_seconds": 180.0,
                    "resolution": "1920x1080",
                    "codec": "h264",
                    "has_audio": True,
                }
                self.assertTrue(is_package_complete(pkg))
                audit = audit_package_dir(pkg)
                self.assertEqual(audit["package_status"], "complete")
                self.assertEqual(audit["youtube_title"], "Test Song")
                self.assertEqual(audit["detected_mood"], "hope")

    def test_missing_files_incomplete(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pkg = Path(tmp) / "broken_pkg"
            pkg.mkdir()
            (pkg / "final.mp4").write_bytes(b"x")
            audit = audit_package_dir(pkg)
            self.assertEqual(audit["package_status"], "incomplete")
            self.assertIn("thumbnail.jpg", audit["missing_files"])

    def test_broken_final_mp4(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pkg = self._make_complete_package(Path(tmp), "bad_video")
            with mock.patch("agents.review_audit.probe_video_info") as probe:
                probe.return_value = {
                    "ok": False,
                    "duration_seconds": None,
                    "resolution": None,
                    "codec": None,
                    "has_audio": False,
                }
                audit = audit_package_dir(pkg)
                self.assertEqual(audit["package_status"], "broken")

    def test_csv_created(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pkg = self._make_complete_package(root, "csv_song")
            with mock.patch("agents.review_audit.probe_video_info") as probe:
                probe.return_value = {
                    "ok": True,
                    "duration_seconds": 120.0,
                    "resolution": "1920x1080",
                    "codec": "h264",
                    "has_audio": True,
                }
                audit = audit_package_dir(pkg)
                csv_path = root / "review_sheet.csv"
                write_review_sheet_csv([audit], csv_path)
                self.assertTrue(csv_path.is_file())
                with csv_path.open(encoding="utf-8") as fh:
                    reader = csv.DictReader(fh)
                    rows = list(reader)
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["song_slug"], "csv_song")
                self.assertEqual(rows[0]["review_status"], "pending")
                self.assertEqual(list(rows[0].keys()), CSV_COLUMNS)

    def test_preserve_review_status_and_notes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            csv_path = root / "review_sheet.csv"
            with csv_path.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
                writer.writeheader()
                writer.writerow({
                    "song_slug": "keep_me",
                    "package_status": "complete",
                    "youtube_title": "Old Title",
                    "duration_seconds": "100",
                    "resolution": "1920x1080",
                    "detected_mood": "calm",
                    "lyrics_status": "missing",
                    "visual_mood_match_score": "10",
                    "review_status": "approved",
                    "notes": "looks good",
                    "final_mp4": "",
                    "thumbnail": "",
                    "metadata_json": "",
                    "render_report": "",
                })

            pkg = self._make_complete_package(root, "keep_me")
            with mock.patch("agents.review_audit.probe_video_info") as probe:
                probe.return_value = {
                    "ok": True,
                    "duration_seconds": 200.0,
                    "resolution": "1920x1080",
                    "codec": "h264",
                    "has_audio": True,
                }
                audit = audit_package_dir(pkg)
                write_review_sheet_csv([audit], csv_path)

            with csv_path.open(encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(rows[0]["review_status"], "approved")
            self.assertEqual(rows[0]["notes"], "looks good")
            self.assertEqual(rows[0]["duration_seconds"], "200.0")

    def test_run_review_audit_writes_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._make_complete_package(root, "audit_one")
            with mock.patch("agents.review_audit.probe_video_info") as probe:
                probe.return_value = {
                    "ok": True,
                    "duration_seconds": 90.0,
                    "resolution": "1920x1080",
                    "codec": "h264",
                    "has_audio": True,
                }
                report = run_review_audit(root)
            self.assertEqual(report["total_packages"], 1)
            self.assertEqual(report["complete"], 1)
            self.assertTrue((root / "review_audit.json").is_file())
            self.assertTrue((root / "review_sheet.csv").is_file())

    def test_failed_package_writes_failed_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = {"review_queue_dir": str(Path(tmp) / "review")}
            entry = record_failed_package(
                song_slug="fail_song",
                music_file="/tmp/song.mp3",
                error="qc failed",
                stage="render",
                cfg=cfg,
            )
            self.assertEqual(entry["song_slug"], "fail_song")
            failed_path = Path(tmp) / "review" / "_failed.json"
            self.assertTrue(failed_path.is_file())
            data = json.loads(failed_path.read_text(encoding="utf-8"))
            self.assertEqual(len(data["failures"]), 1)


if __name__ == "__main__":
    unittest.main()
