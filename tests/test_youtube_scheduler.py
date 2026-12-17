"""Tests for YouTube scheduler."""
from __future__ import annotations

import csv
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from agents.review_audit import CSV_COLUMNS
from agents.youtube_scheduler import (
    build_schedule_slots,
    default_start_date,
    evaluate_schedule_eligibility,
    is_already_scheduled,
    parse_times,
    record_schedule_failure,
    schedule_approved,
    scan_schedule_candidates,
    to_youtube_publish_at,
    update_review_sheet_scheduled,
)


class TestYoutubeScheduler(unittest.TestCase):
    def _cfg(self, tmp: str) -> dict:
        review = Path(tmp) / "review"
        return {
            "review_queue_dir": str(review),
            "youtube_token_path": str(Path(tmp) / "token.json"),
            "youtube_category_id": "10",
            "schedule_timezone": "America/New_York",
        }

    def _complete_package(self, review_root: Path, slug: str, *, review_status: str = "approved") -> Path:
        pkg = review_root / slug
        pkg.mkdir(parents=True)
        (pkg / "final.mp4").write_bytes(b"video")
        (pkg / "thumbnail.jpg").write_bytes(b"jpg")
        (pkg / "youtube_metadata.json").write_text(
            json.dumps({
                "youtube_title": f"Title {slug}",
                "youtube_description": "Desc",
                "youtube_tags": ["music"],
            }),
            encoding="utf-8",
        )
        (pkg / "render_report.json").write_text('{"status": "rendered"}', encoding="utf-8")

        csv_path = review_root / "review_sheet.csv"
        row = {col: "" for col in CSV_COLUMNS}
        row.update({
            "song_slug": slug,
            "package_status": "complete",
            "youtube_title": f"Title {slug}",
            "review_status": review_status,
            "notes": "keep this note",
        })
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            writer.writerow(row)
        return pkg

    def _mock_complete_audit(self) -> mock.Mock:
        return mock.patch(
            "agents.youtube_scheduler.audit_package_dir",
            return_value={"package_status": "complete"},
        )

    def test_parse_times_matches_daily_limit(self) -> None:
        times = parse_times("08:00,14:00,20:00", 3)
        self.assertEqual(times, ["08:00", "14:00", "20:00"])

    def test_parse_times_wrong_count_raises(self) -> None:
        with self.assertRaises(ValueError):
            parse_times("08:00,14:00", 3)

    def test_build_schedule_slots_nine_across_three_days(self) -> None:
        eligible = [{"song_slug": f"song_{i}", "youtube_title": f"T{i}"} for i in range(9)]
        plans = build_schedule_slots(
            eligible,
            daily_limit=3,
            times=["08:00", "14:00", "20:00"],
            start_date=date(2026, 6, 15),
            tz_name="America/New_York",
        )
        self.assertEqual(len(plans), 9)
        self.assertEqual(plans[0]["date"], "2026-06-15")
        self.assertEqual(plans[0]["time"], "08:00")
        self.assertEqual(plans[3]["date"], "2026-06-16")
        self.assertEqual(plans[3]["time"], "08:00")
        self.assertEqual(plans[8]["date"], "2026-06-17")
        self.assertEqual(plans[8]["time"], "20:00")
        self.assertIn("scheduled_publish_at_youtube", plans[0])

    def test_skip_non_approved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            review = Path(cfg["review_queue_dir"])
            pkg = self._complete_package(review, "pending_song", review_status="pending")
            with self._mock_complete_audit():
                verdict = evaluate_schedule_eligibility(pkg, cfg=cfg)
            self.assertFalse(verdict["eligible"])

    def _complete_packages(self, review_root: Path, slugs: list[str]) -> None:
        rows: list[dict[str, str]] = []
        for slug in slugs:
            pkg = review_root / slug
            pkg.mkdir(parents=True, exist_ok=True)
            (pkg / "final.mp4").write_bytes(b"video")
            (pkg / "thumbnail.jpg").write_bytes(b"jpg")
            (pkg / "youtube_metadata.json").write_text(
                json.dumps({
                    "youtube_title": f"Title {slug}",
                    "youtube_description": "Desc",
                    "youtube_tags": ["music"],
                }),
                encoding="utf-8",
            )
            (pkg / "render_report.json").write_text('{"status": "rendered"}', encoding="utf-8")
            row = {col: "" for col in CSV_COLUMNS}
            row.update({
                "song_slug": slug,
                "package_status": "complete",
                "youtube_title": f"Title {slug}",
                "review_status": "approved",
                "notes": "",
            })
            rows.append(row)
        csv_path = review_root / "review_sheet.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)

    def test_dry_run_planned_schedule(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            review = Path(cfg["review_queue_dir"])
            self._complete_packages(review, ["song_a", "song_b", "song_c"])
            with self._mock_complete_audit():
                report = schedule_approved(
                    cfg=cfg,
                    daily_limit=3,
                    limit=3,
                    start_date="2026-06-20",
                    dry_run=True,
                )
            self.assertTrue(report["dry_run"])
            self.assertEqual(report["attempted"], 3)
            self.assertEqual(len(report["planned_schedule"]), 3)
            self.assertEqual(report["results"][0]["status"], "dry_run")

    def test_schedule_mock_success_updates_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            review = Path(cfg["review_queue_dir"])
            self._complete_package(review, "sched_me")
            Path(cfg["youtube_token_path"]).write_text("{}", encoding="utf-8")

            with self._mock_complete_audit():
                with mock.patch("agents.youtube_scheduler._load_youtube_client") as client:
                    client.return_value = mock.MagicMock()
                    with mock.patch(
                        "agents.youtube_scheduler._upload_scheduled_video",
                        return_value="vid999",
                    ):
                        with mock.patch("agents.youtube_scheduler._upload_thumbnail"):
                            report = schedule_approved(
                                cfg=cfg,
                                daily_limit=3,
                                limit=1,
                                start_date="2026-06-20",
                            )
            self.assertEqual(report["scheduled_count"], 1)
            self.assertTrue(is_already_scheduled("sched_me", cfg))
            with (review / "review_sheet.csv").open(encoding="utf-8") as fh:
                row = next(r for r in csv.DictReader(fh) if r["song_slug"] == "sched_me")
            self.assertEqual(row["review_status"], "scheduled")
            self.assertEqual(row["video_id"], "vid999")
            self.assertEqual(row["notes"], "keep this note")

    def test_failure_writes_schedule_failed_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            entry = record_schedule_failure(
                song_slug="bad",
                stage="schedule",
                error="api down",
                cfg=cfg,
            )
            self.assertEqual(entry["song_slug"], "bad")
            self.assertTrue((Path(cfg["review_queue_dir"]) / "_schedule_failed.json").is_file())

    def test_to_youtube_publish_at_utc(self) -> None:
        from datetime import datetime, timezone
        from zoneinfo import ZoneInfo

        dt = datetime(2026, 6, 20, 8, 0, tzinfo=ZoneInfo("America/New_York"))
        out = to_youtube_publish_at(dt)
        self.assertTrue(out.endswith("Z"))
        self.assertIn("T", out)

    def test_update_review_sheet_scheduled(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = self._cfg(tmp)
            review = Path(cfg["review_queue_dir"])
            self._complete_package(review, "row_update")
            update_review_sheet_scheduled(
                "row_update",
                scheduled_publish_at="2026-06-20T12:00:00+00:00",
                youtube_url="https://youtube.com/watch?v=abc",
                video_id="abc",
                cfg=cfg,
            )
            with (review / "review_sheet.csv").open(encoding="utf-8") as fh:
                row = next(r for r in csv.DictReader(fh) if r["song_slug"] == "row_update")
            self.assertEqual(row["review_status"], "scheduled")
            self.assertEqual(row["youtube_url"], "https://youtube.com/watch?v=abc")


if __name__ == "__main__":
    unittest.main()
