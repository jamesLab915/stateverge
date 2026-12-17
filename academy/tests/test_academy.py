import os
import re
import socket
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from academy.auth import today
from academy.curriculum import FORBIDDEN_PHRASES, SYLLABUS, validate_curriculum
from academy.i18n import I18N
from academy.planner import build_plan, study_dates
from academy.standards import SOURCES


def _csrf(html: str) -> str:
    match = re.search(r'name="csrf" value="([^"]+)"', html)
    if not match:
        raise AssertionError(html[:500])
    return match.group(1)


class AcademyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["ACADEMY_DB"] = str(Path(self.tmp.name) / "academy.sqlite")
        os.environ["ACADEMY_SESSION_SECRET"] = "test-secret"
        os.environ["ACADEMY_ALLOW_PAID_API"] = "0"
        os.environ.pop("XAI_API_KEY", None)
        from academy.app import create_app

        self.client = TestClient(create_app())

    def tearDown(self) -> None:
        self.client.close()
        self.tmp.cleanup()

    def register(self, email: str = "mei@example.com") -> str:
        token = _csrf(self.client.get("/register").text)
        response = self.client.post(
            "/register",
            data={"csrf": token, "email": email, "password": "password1", "name": "Mei"},
            follow_redirects=False,
        )
        self.assertEqual(response.status_code, 303)
        return _csrf(self.client.get("/dashboard").text)

    def test_curriculum_and_sources_are_original(self):
        self.assertEqual(validate_curriculum(), [])
        self.assertEqual(len(SYLLABUS), 30)
        self.assertEqual(set(I18N["zh"]), set(I18N["en"]))
        for source in SOURCES:
            self.assertTrue(source["url"].startswith("https://"))
            self.assertEqual(source["date_type"], "recorded_not_fetched")
            blob = " ".join(source.values()).lower()
            for phrase in FORBIDDEN_PHRASES:
                self.assertNotIn(phrase, blob)

    def test_package_does_not_touch_local_production_resources(self):
        root = Path(__file__).resolve().parents[1]
        banned = ("/Volumes/", ".secrets", "launchctl", "DJI_", "youtube_upload", "load_dotenv", "api.openai.com", "api.x.ai")
        for path in root.rglob("*"):
            if path.suffix not in {".py", ".json", ".html", ".css"}:
                continue
            if path.name == "test_academy.py":
                continue
            text = path.read_text(encoding="utf-8")
            for item in banned:
                self.assertNotIn(item, text, f"{path} contains {item}")

    def test_home_defaults_to_chinese_and_can_switch(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("学院", page.text)
        token = _csrf(page.text)
        switched = self.client.post("/lang", data={"csrf": token, "lang": "en", "next": "/"}, follow_redirects=True)
        self.assertIn("STATEVERGE ACADEMY", switched.text)
        self.assertIn("Internal Levels", switched.text)

    def test_register_hashes_password_and_plans_can_be_rebuilt(self):
        token = self.register()
        db = Path(os.environ["ACADEMY_DB"]).read_bytes()
        self.assertNotIn(b"password1", db)
        target = (today() + timedelta(days=40)).isoformat()
        saved = self.client.post(
            "/plan",
            data={
                "csrf": token,
                "days_per_week": "7",
                "minutes_per_day": "15",
                "target_track": "foundations",
                "target_date": target,
            },
            follow_redirects=True,
        )
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.text.count("/lessons/l0-"), 2)
        self.assertIn("这一课的建议时长", saved.text)
        token = _csrf(saved.text)
        narrowed = self.client.post(
            "/plan",
            data={
                "csrf": token,
                "days_per_week": "1",
                "minutes_per_day": "60",
                "target_track": "foundations",
                "target_date": target,
            },
            follow_redirects=True,
        )
        self.assertIn("/lessons/l0-hello", narrowed.text)
        self.assertNotIn("这一课的建议时长", narrowed.text)

    def test_quiz_mistake_review_and_progress(self):
        token = self.register("lin@example.com")
        response = self.client.post(
            "/lessons/l0-hello/quiz",
            data={"csrf": token, "q_l0-hello-1": "b", "q_l0-hello-2": "b", "q_l0-hello-3": "a"},
            follow_redirects=True,
        )
        self.assertIn("2 / 3", response.text)
        mistakes = self.client.get("/mistakes")
        self.assertIn("哪一句是合适的回应", mistakes.text)
        token = _csrf(mistakes.text)
        reviewed = self.client.post(
            "/mistakes/review",
            data={"csrf": token, "lesson_id": "l0-hello", "item_id": "l0-hello-1"},
            follow_redirects=True,
        )
        self.assertIn("reviewed", reviewed.text)
        progress = self.client.get("/progress")
        self.assertIn("1 / 2", progress.text)
        self.assertIn("greeting", progress.text)

    def test_tutor_never_calls_a_model(self):
        with mock.patch.object(socket, "create_connection", side_effect=AssertionError("network was opened")):
            token = self.register("coach@example.com")
            secret = "PRIVATE-QUESTION-should-not-be-stored"
            page = self.client.post("/tutor", data={"csrf": token, "message": f"receipt {secret}"}, follow_redirects=True)
        self.assertEqual(page.status_code, 200)
        self.assertTrue(("没有发出任何 API 请求" in page.text) or ("No API request" in page.text))
        self.assertIn("receipt", page.text)
        stored = Path(os.environ["ACADEMY_DB"]).read_bytes()
        self.assertNotIn(secret.encode(), stored)
        health = self.client.get("/healthz").json()
        self.assertFalse(health["paid_api_calls"])
        self.assertFalse(health["scans_local_media"])
        self.assertFalse(health["grok_called"])

    def test_paid_flag_still_does_not_send(self):
        os.environ["ACADEMY_ALLOW_PAID_API"] = "1"
        from academy.tutor import reply

        result = reply("hello", "zh")
        self.assertEqual(result["reason"], "paid_provider_not_built")
        self.assertIn("没有发送", result["text"])

    def test_study_dates_follow_weekday_budget(self):
        start = today()
        dates = study_dates(start, 1, start + timedelta(days=13))
        self.assertTrue(dates)
        self.assertTrue(all(item.weekday() == 0 for item in dates))
        rows = build_plan(
            track="college",
            start=start,
            until=start + timedelta(days=21),
            days_per_week=7,
            minutes_per_day=30,
            completed=set(),
        )
        self.assertEqual([row["lesson_id"] for row in rows], ["l4-email"])
        self.assertEqual(rows[0]["fit"], "short")


if __name__ == "__main__":
    unittest.main()
