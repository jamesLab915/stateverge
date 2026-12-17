"""Tests for safe YouTube uploader."""
from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from agents.review_audit import CSV_COLUMNS
from agents.youtube_uploader import (
    evaluate_upload_eligibility,
    is_already_uploaded,
    load_upload_registry,
    record_upload_failure,
    scan_upload_candidates,
    update_review_sheet_upload_status,
    upload_approved,
    upload_one_package,
    validate_privacy,
)


class TestYoutubeUploader(unittest.TestCase):
    def _cfg(self, tmp: str) -> dict:
        review = Path(tmp) / "review"
        return {
            "review_queue_dir": str(review),
            "youtube_token_path": str(Path(tmp) / "token.json"),
            "youtube_client_secrets": str(Path(tmp) / "secrets.json"),
            "youtube_category_id": "10",
        }

    def _complete_package(self, review_root: Path, slug: str, *, review_status: str = "approved") -> Path:
        pkg = review_root / slug
        pkg.mkdir(parents=True)
        (pkg / "final.mp4").write_bytes(b"video")
        (pkg / "thumbnail.jpg").write_bytes(b"jpg")
        (pkg / "youtube_metadata.json").write_text(
            json.dumps({
                "youtube_title": "Test Song Title",
                "youtube_description": "Desc",
                "youtube_tags": ["healing", "music"],
            }),
            encoding="utf-8",
        )
        (pkg / "render_report.json").write_text('{"status": "rendered"}', encoding="utf-8")

        csv_path = review_root / "review_sheet.csv"
        rows: list[dict[str, str]] = []
        if csv_path.is_file():
            with csv_path.open(encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
        rows.append({
            "song_slug": slug,
            "package_status": "complete",
            "youtube_title": "Test Song Title",
            "duration_seconds": "120",
            "resolution": "1920x1080",
            "detected_mood": "hope",
            "lyrics_status": "missing",
            "visual_mood_match_score": "40",
            "review_status": review_status,
            "notes": "human note",
            "final_mp4": str(pkg / "final.mp4"),
            "thumbnail": str(pkg / "thumbnail.jpg"),
            "metadata_json": str(pkg / "youtube_metadata.json"),
            "render_report": str(pkg / "render_report.json"),
        })
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
        return pkg

    def test_public_privacy_allowed(self) -> None:
        self.assertEqual(validate_privacy("public"), "public")
        self.assertEqual(validate_privacy(""), "public")

    def test_private_and_unlisted_allowed(self) -> None:
        self.assertEqual(validate_privacy("private"), "private")
        self.assertEqual(validate_privacy("unlisted"), "unlisted")

    def _mock_complete_audit(self) -> mock.Mock:
        return mock.patch(
            "agents.youtube_uploader.audit_package_dir",
            return_value={"package_status": "complete"},
        )

    def test_eligible_approved_complete(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            review = Path(cfg["review_queue_dir"])
            pkg = self._complete_package(review, "hope_song")
            with self._mock_complete_audit():
                verdict = evaluate_upload_eligibility(pkg, cfg=cfg)
            self.assertTrue(verdict["eligible"])

    def test_skip_pending(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            review = Path(cfg["review_queue_dir"])
            pkg = self._complete_package(review, "pending_song", review_status="pending")
            with self._mock_complete_audit():
                verdict = evaluate_upload_eligibility(pkg, cfg=cfg)
            self.assertFalse(verdict["eligible"])
            self.assertIn("pending", verdict["reason"])

    def test_skip_already_uploaded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            review = Path(cfg["review_queue_dir"])
            pkg = self._complete_package(review, "done_song")
            reg_path = review / "upload_registry.json"
            reg_path.write_text(
                json.dumps({
                    "uploads": [{
                        "song_slug": "done_song",
                        "upload_status": "uploaded",
                        "video_id": "abc123",
                    }],
                }),
                encoding="utf-8",
            )
            with self._mock_complete_audit():
                verdict = evaluate_upload_eligibility(pkg, cfg=cfg, force=False)
            self.assertFalse(verdict["eligible"])
            self.assertEqual(verdict["reason"], "already_uploaded")

    def test_dry_run_upload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            review = Path(cfg["review_queue_dir"])
            self._complete_package(review, "dry_song")
            with self._mock_complete_audit():
                report = upload_approved(cfg=cfg, dry_run=True, limit=1)
            self.assertTrue(report["dry_run"])
            self.assertEqual(report["attempted"], 1)
            self.assertEqual(report["results"][0]["status"], "dry_run")
            self.assertEqual(report["results"][0]["privacy"], "public")

    def test_upload_mock_success(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            review = Path(cfg["review_queue_dir"])
            pkg = self._complete_package(review, "upload_me")
            Path(cfg["youtube_token_path"]).write_text("{}", encoding="utf-8")

            with self._mock_complete_audit():
                with mock.patch("agents.youtube_uploader._load_youtube_client") as client:
                    yt = mock.MagicMock()
                    client.return_value = yt
                    with mock.patch("agents.youtube_uploader._upload_video", return_value="vid123"):
                        with mock.patch("agents.youtube_uploader._upload_thumbnail"):
                            res = upload_one_package(pkg, cfg=cfg, privacy="private")
            self.assertEqual(res["status"], "uploaded")
            self.assertEqual(res["video_id"], "vid123")
            self.assertTrue(is_already_uploaded("upload_me", cfg))

            csv_path = review / "review_sheet.csv"
            with csv_path.open(encoding="utf-8") as fh:
                row = next(r for r in csv.DictReader(fh) if r["song_slug"] == "upload_me")
            self.assertEqual(row["review_status"], "uploaded_private")
            self.assertEqual(row["notes"], "human note")

    def test_failure_writes_upload_failed_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            entry = record_upload_failure(
                song_slug="fail_slug",
                stage="upload",
                error="api error",
                cfg=cfg,
            )
            self.assertEqual(entry["song_slug"], "fail_slug")
            failed = Path(cfg["review_queue_dir"]) / "_upload_failed.json"
            self.assertTrue(failed.is_file())

    def test_update_review_sheet_preserves_notes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            review = Path(cfg["review_queue_dir"])
            self._complete_package(review, "note_song")
            update_review_sheet_upload_status("note_song", review_status="uploaded_unlisted", cfg=cfg)
            with (review / "review_sheet.csv").open(encoding="utf-8") as fh:
                row = next(r for r in csv.DictReader(fh) if r["song_slug"] == "note_song")
            self.assertEqual(row["review_status"], "uploaded_unlisted")
            self.assertEqual(row["notes"], "human note")

    def test_scan_upload_candidates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            review = Path(cfg["review_queue_dir"])
            self._complete_package(review, "ok_song")
            self._complete_package(review, "wait_song", review_status="pending")
            with self._mock_complete_audit():
                scan = scan_upload_candidates(cfg=cfg)
            self.assertEqual(scan["eligible_count"], 1)
            self.assertEqual(scan["skipped_count"], 1)


if __name__ == "__main__":
    unittest.main()
