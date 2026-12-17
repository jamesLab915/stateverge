"""Academy web app. Binds to localhost and does not load the repo .env."""

from __future__ import annotations

import inspect
import os
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from academy.auth import authenticate, create_user, fresh_session, read_session, sign_session, today, user_by_id, utc_now
from academy.curriculum import (
    CHARACTERS,
    LESSONS,
    LEVELS,
    PLACEMENT_ESL,
    PLACEMENT_MATH,
    SYLLABUS,
    TRACKS,
    VIDEO_LAB,
    esl_band,
    lesson_by_id,
    math_band,
    published_lessons,
    suggest_track,
    validate_curriculum,
)
from academy.db import connect, init_db
from academy.i18n import I18N, text
from academy.planner import build_plan
from academy.stats import add_daily, progress_snapshot
from academy import tutor

ROOT = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(ROOT / "templates"))
_RENDER_PARAMS = list(inspect.signature(templates.TemplateResponse).parameters)


async def read_form(request: Request) -> dict[str, str]:
    """Parse URL-encoded forms without the python-multipart package."""
    parsed = parse_qs((await request.body()).decode("utf-8"), keep_blank_values=True)
    return {key: values[-1] for key, values in parsed.items()}


def create_app() -> FastAPI:
    errors = validate_curriculum()
    if errors:
        raise RuntimeError("; ".join(errors))
    init_db()
    app = FastAPI(title="STATEVERGE ACADEMY", docs_url=None, redoc_url=None)
    app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")

    @app.middleware("http")
    async def guard_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    def lang_of(request: Request) -> str:
        value = request.cookies.get("sv_lang", "zh")
        return value if value in I18N else "zh"

    def session_of(request: Request) -> tuple[dict, bool]:
        data = read_session(request.cookies.get("sv_academy"))
        if not data.get("csrf"):
            data = fresh_session(data.get("uid"))
            return data, True
        return data, False

    def render(request: Request, name: str, session: dict, context: dict, status_code: int = 200, clear: bool = False):
        lang = lang_of(request)
        user = user_by_id(session["uid"]) if session.get("uid") else None
        payload = {
            "request": request,
            "lang": lang,
            "t": lambda key: text(lang, key),
            "user": dict(user) if user else None,
            "levels": LEVELS,
            "tracks": TRACKS,
            "csrf": session.get("csrf", ""),
        }
        payload.update(context)
        if _RENDER_PARAMS[0] == "request":
            response = templates.TemplateResponse(request, name, payload, status_code=status_code)
        else:
            response = templates.TemplateResponse(name, payload, status_code=status_code)
        if clear:
            response.delete_cookie("sv_academy")
        else:
            response.set_cookie(
                "sv_academy",
                sign_session(session),
                httponly=True,
                samesite="lax",
                max_age=14 * 24 * 3600,
            )
        return response

    def safe_next(value: str | None) -> str:
        if value and value.startswith("/") and not value.startswith("//"):
            return value
        return "/dashboard"

    def require_user(request: Request, session: dict):
        user = user_by_id(session["uid"]) if session.get("uid") else None
        if user is None:
            return None, RedirectResponse(f"/login?next={request.url.path}", status_code=303)
        return user, None

    def check_csrf(request_session: dict, form_token: str) -> bool:
        return bool(form_token) and form_token == request_session.get("csrf")

    @app.get("/healthz")
    def healthz():
        return {
            "service": "stateverge-academy",
            "paid_api_calls": False,
            "grok_called": False,
            "loads_project_env": False,
            "scans_local_media": False,
            "ai_stop": tutor.ai_stop_active(),
            "video_lab": VIDEO_LAB["status"],
        }

    @app.get("/")
    def home(request: Request):
        session, _new = session_of(request)
        published = len(published_lessons())
        outlines = sum(1 for row in SYLLABUS if row["status"] == "outline")
        return render(request, "home.html", session, {"published": published, "outlines": outlines})

    @app.post("/lang")
    async def set_lang(request: Request):
        form = await read_form(request)
        session, _new = session_of(request)
        if not check_csrf(session, str(form.get("csrf", ""))):
            return RedirectResponse("/", status_code=303)
        choice = str(form.get("lang", "zh"))
        target = safe_next(str(form.get("next", "/")))
        response = RedirectResponse(target, status_code=303)
        response.set_cookie("sv_lang", "en" if choice == "en" else "zh", samesite="lax", max_age=365 * 24 * 3600)
        response.set_cookie("sv_academy", sign_session(session), httponly=True, samesite="lax", max_age=14 * 24 * 3600)
        return response

    @app.get("/register")
    def register_form(request: Request):
        session, _new = session_of(request)
        return render(request, "auth.html", session, {"mode": "register", "error": ""})

    @app.post("/register")
    async def register_post(request: Request):
        form = await read_form(request)
        session, _new = session_of(request)
        if not check_csrf(session, str(form.get("csrf", ""))):
            return render(request, "auth.html", session, {"mode": "register", "error": "csrf"}, status_code=400)
        try:
            user_id = create_user(str(form.get("email", "")), str(form.get("password", "")), str(form.get("name", "")))
        except ValueError as exc:
            return render(request, "auth.html", session, {"mode": "register", "error": str(exc)}, status_code=400)
        session = fresh_session(user_id)
        response = RedirectResponse("/dashboard", status_code=303)
        response.set_cookie("sv_academy", sign_session(session), httponly=True, samesite="lax", max_age=14 * 24 * 3600)
        return response

    @app.get("/login")
    def login_form(request: Request):
        session, _new = session_of(request)
        return render(request, "auth.html", session, {"mode": "login", "error": "", "next": safe_next(request.query_params.get("next"))})

    @app.post("/login")
    async def login_post(request: Request):
        form = await read_form(request)
        session, _new = session_of(request)
        if not check_csrf(session, str(form.get("csrf", ""))):
            return render(request, "auth.html", session, {"mode": "login", "error": "csrf", "next": "/dashboard"}, status_code=400)
        user_id = authenticate(str(form.get("email", "")), str(form.get("password", "")))
        if not user_id:
            return render(request, "auth.html", session, {"mode": "login", "error": "bad", "next": safe_next(str(form.get("next", "")))}, status_code=400)
        session = fresh_session(user_id)
        response = RedirectResponse(safe_next(str(form.get("next", ""))), status_code=303)
        response.set_cookie("sv_academy", sign_session(session), httponly=True, samesite="lax", max_age=14 * 24 * 3600)
        return response

    @app.post("/logout")
    async def logout(request: Request):
        form = await read_form(request)
        session, _new = session_of(request)
        if not check_csrf(session, str(form.get("csrf", ""))):
            return RedirectResponse("/", status_code=303)
        response = RedirectResponse("/", status_code=303)
        response.delete_cookie("sv_academy")
        return response

    @app.get("/dashboard")
    def dashboard(request: Request):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        with connect() as conn:
            upcoming = conn.execute(
                """
                SELECT lesson_id, scheduled_on, fit, status FROM plan_items
                WHERE user_id = ? AND status = 'planned' ORDER BY scheduled_on, id LIMIT 5
                """,
                (user["id"],),
            ).fetchall()
            log = conn.execute(
                "SELECT minutes, correct, incorrect FROM daily_logs WHERE user_id = ? AND day = ?",
                (user["id"], today().isoformat()),
            ).fetchone()
        rows = []
        for row in upcoming:
            lesson = lesson_by_id(row["lesson_id"])
            rows.append({**dict(row), "title_zh": lesson["title_zh"] if lesson else row["lesson_id"], "title_en": lesson["title_en"] if lesson else row["lesson_id"]})
        return render(
            request,
            "dashboard.html",
            session,
            {"upcoming": rows, "log": dict(log) if log else None, "suggestion": suggest_track(user["esl_level"], user["math_band"])},
        )

    def placement_page(request: Request, session: dict, user, kind: str, error: str = "", status_code: int = 200):
        questions = PLACEMENT_ESL if kind == "esl" else PLACEMENT_MATH
        return render(
            request,
            "placement.html",
            session,
            {"kind": kind, "questions": questions, "error": error, "not_official": True},
            status_code=status_code,
        )

    @app.get("/placement/esl")
    def placement_esl(request: Request):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        return placement_page(request, session, user, "esl")

    @app.get("/placement/math")
    def placement_math(request: Request):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        return placement_page(request, session, user, "math")

    @app.post("/placement/{kind}")
    async def placement_post(request: Request, kind: str):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        if kind not in {"esl", "math"}:
            return JSONResponse({"error": "unknown"}, status_code=404)
        form = await read_form(request)
        if not check_csrf(session, str(form.get("csrf", ""))):
            return placement_page(request, session, user, kind, error="csrf", status_code=400)
        questions = PLACEMENT_ESL if kind == "esl" else PLACEMENT_MATH
        correct = 0
        for question in questions:
            if str(form.get(f"q_{question['id']}", "")) == question["answer"]:
                correct += 1
        result = esl_band(correct) if kind == "esl" else math_band(correct)
        with connect() as conn:
            conn.execute(
                "INSERT INTO placement_attempts (user_id, kind, score, result, created_at) VALUES (?, ?, ?, ?, ?)",
                (user["id"], kind, correct, result, utc_now()),
            )
            if kind == "esl":
                conn.execute("UPDATE profiles SET esl_level = ?, updated_at = ? WHERE user_id = ?", (result, utc_now(), user["id"]))
            else:
                conn.execute("UPDATE profiles SET math_band = ?, updated_at = ? WHERE user_id = ?", (result, utc_now(), user["id"]))
            conn.commit()
        return RedirectResponse(f"/placement/{kind}/result", status_code=303)

    @app.get("/placement/{kind}/result")
    def placement_result(request: Request, kind: str):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        column = "esl_level" if kind == "esl" else "math_band"
        if column not in {"esl_level", "math_band"}:
            return RedirectResponse("/dashboard", status_code=303)
        with connect() as conn:
            attempt = conn.execute(
                "SELECT score, result FROM placement_attempts WHERE user_id = ? AND kind = ? ORDER BY id DESC LIMIT 1",
                (user["id"], kind),
            ).fetchone()
        if attempt is None:
            return RedirectResponse(f"/placement/{kind}", status_code=303)
        fresh = user_by_id(user["id"])
        return render(
            request,
            "placement_result.html",
            session,
            {
                "kind": kind,
                "score": attempt["score"],
                "total": len(PLACEMENT_ESL if kind == "esl" else PLACEMENT_MATH),
                "result": attempt["result"],
                "suggestion": suggest_track(fresh["esl_level"], fresh["math_band"]),
            },
        )

    @app.get("/plan")
    def plan_form(request: Request):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        with connect() as conn:
            items = conn.execute(
                "SELECT lesson_id, scheduled_on, fit, status FROM plan_items WHERE user_id = ? ORDER BY scheduled_on",
                (user["id"],),
            ).fetchall()
        view = []
        for row in items:
            lesson = lesson_by_id(row["lesson_id"])
            view.append({**dict(row), "title_zh": lesson["title_zh"], "title_en": lesson["title_en"], "minutes": lesson["minutes"]})
        return render(
            request,
            "plan.html",
            session,
            {"items": view, "suggestion": suggest_track(user["esl_level"], user["math_band"]), "error": ""},
        )

    @app.post("/plan")
    async def plan_post(request: Request):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        form = await read_form(request)
        if not check_csrf(session, str(form.get("csrf", ""))):
            return render(request, "plan.html", session, {"items": [], "suggestion": "survival", "error": "csrf"}, status_code=400)
        try:
            days = int(form.get("days_per_week", "0"))
            minutes = int(form.get("minutes_per_day", "0"))
            track = str(form.get("target_track", ""))
            target = date.fromisoformat(str(form.get("target_date", "")))
        except ValueError:
            return render(request, "plan.html", session, {"items": [], "suggestion": suggest_track(user["esl_level"], user["math_band"]), "error": "invalid"}, status_code=400)
        if track not in TRACKS or not 1 <= days <= 7 or not 15 <= minutes <= 180 or target < today():
            return render(request, "plan.html", session, {"items": [], "suggestion": suggest_track(user["esl_level"], user["math_band"]), "error": "invalid"}, status_code=400)
        with connect() as conn:
            done = {
                row["lesson_id"]
                for row in conn.execute("SELECT lesson_id FROM plan_items WHERE user_id = ? AND status = 'completed'", (user["id"],))
            }
            rows = build_plan(
                track=track,
                start=today(),
                until=target,
                days_per_week=days,
                minutes_per_day=minutes,
                completed=done,
            )
            conn.execute("DELETE FROM plan_items WHERE user_id = ? AND status = 'planned'", (user["id"],))
            for row in rows:
                conn.execute(
                    """
                    INSERT INTO plan_items (user_id, lesson_id, scheduled_on, status, fit)
                    VALUES (?, ?, ?, 'planned', ?)
                    ON CONFLICT(user_id, lesson_id) DO UPDATE SET
                        scheduled_on = excluded.scheduled_on,
                        status = 'planned',
                        fit = excluded.fit
                    WHERE plan_items.status != 'completed'
                    """,
                    (user["id"], row["lesson_id"], row["scheduled_on"], row["fit"]),
                )
            conn.execute(
                """
                UPDATE profiles
                SET days_per_week = ?, minutes_per_day = ?, target_track = ?, target_date = ?, plan_saved = 1, updated_at = ?
                WHERE user_id = ?
                """,
                (days, minutes, track, target.isoformat(), utc_now(), user["id"]),
            )
            conn.commit()
        return RedirectResponse("/plan", status_code=303)

    @app.get("/syllabus")
    def syllabus(request: Request):
        session, _new = session_of(request)
        return render(request, "syllabus.html", session, {"days": SYLLABUS})

    @app.get("/courses")
    def courses(request: Request):
        session, _new = session_of(request)
        user = user_by_id(session["uid"]) if session.get("uid") else None
        done: set[str] = set()
        if user:
            with connect() as conn:
                done = {
                    row["lesson_id"]
                    for row in conn.execute("SELECT lesson_id FROM plan_items WHERE user_id = ? AND status = 'completed'", (user["id"],))
                }
        return render(request, "courses.html", session, {"lessons": LESSONS, "done": done})

    @app.get("/lessons/{lesson_id}")
    def lesson_page(request: Request, lesson_id: str):
        session, _new = session_of(request)
        lesson = lesson_by_id(lesson_id)
        if lesson is None or lesson["status"] != "published":
            return render(request, "message.html", session, {"heading": "404"}, status_code=404)
        vocab_state = {}
        user = user_by_id(session["uid"]) if session.get("uid") else None
        if user:
            with connect() as conn:
                for row in conn.execute(
                    "SELECT term, status FROM vocab_status WHERE user_id = ? AND lesson_id = ?",
                    (user["id"], lesson_id),
                ):
                    vocab_state[row["term"]] = row["status"]
        return render(
            request,
            "lesson.html",
            session,
            {"lesson": lesson, "characters": CHARACTERS if lesson_id == "l1-coffee" else [], "vocab_state": vocab_state, "result": None},
        )

    @app.post("/lessons/{lesson_id}/quiz")
    async def lesson_quiz(request: Request, lesson_id: str):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        lesson = lesson_by_id(lesson_id)
        if lesson is None:
            return render(request, "message.html", session, {"heading": "404"}, status_code=404)
        form = await read_form(request)
        if not check_csrf(session, str(form.get("csrf", ""))):
            return render(request, "lesson.html", session, {"lesson": lesson, "characters": [], "vocab_state": {}, "result": None, "error": "csrf"}, status_code=400)
        graded = []
        correct = 0
        for question in lesson["quiz"]:
            answer = str(form.get(f"q_{question['id']}", ""))
            ok = answer == question["answer"]
            correct += int(ok)
            graded.append({"question": question, "answer": answer, "ok": ok})
        day = today().isoformat()
        with connect() as conn:
            existing = conn.execute(
                "SELECT status FROM plan_items WHERE user_id = ? AND lesson_id = ?",
                (user["id"], lesson_id),
            ).fetchone()
            first = existing is None or existing["status"] != "completed"
            for item in graded:
                question = item["question"]
                conn.execute(
                    """
                    INSERT INTO attempts (user_id, lesson_id, item_id, topic, correct, answer, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (user["id"], lesson_id, question["id"], question["topic"], int(item["ok"]), item["answer"], utc_now()),
                )
                if not item["ok"]:
                    conn.execute(
                        """
                        INSERT INTO mistakes (user_id, lesson_id, item_id, status, times_wrong, updated_at)
                        VALUES (?, ?, ?, 'open', 1, ?)
                        ON CONFLICT(user_id, lesson_id, item_id) DO UPDATE SET
                            status = 'open',
                            times_wrong = mistakes.times_wrong + 1,
                            updated_at = excluded.updated_at
                        """,
                        (user["id"], lesson_id, question["id"], utc_now()),
                    )
            if first:
                conn.execute(
                    """
                    INSERT INTO plan_items (user_id, lesson_id, scheduled_on, status, fit)
                    VALUES (?, ?, ?, 'completed', 'fits')
                    ON CONFLICT(user_id, lesson_id) DO UPDATE SET status = 'completed'
                    """,
                    (user["id"], lesson_id, day),
                )
                add_daily(conn, user["id"], day, min(lesson["minutes"], int(user["minutes_per_day"])), correct, len(graded) - correct)
            conn.commit()
        return render(
            request,
            "lesson.html",
            session,
            {"lesson": lesson, "characters": CHARACTERS if lesson_id == "l1-coffee" else [], "vocab_state": {}, "result": {"correct": correct, "total": len(graded), "graded": graded}},
        )

    @app.post("/lessons/{lesson_id}/vocab")
    async def vocab_post(request: Request, lesson_id: str):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        lesson = lesson_by_id(lesson_id)
        form = await read_form(request)
        if lesson is None or not check_csrf(session, str(form.get("csrf", ""))):
            return RedirectResponse(f"/lessons/{lesson_id}", status_code=303)
        term = str(form.get("term", ""))
        status = str(form.get("status", ""))
        known_terms = {card["en"] for card in lesson["vocab"]}
        if term in known_terms and status in {"known", "learning"}:
            with connect() as conn:
                conn.execute(
                    """
                    INSERT INTO vocab_status (user_id, lesson_id, term, status, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(user_id, lesson_id, term) DO UPDATE SET
                        status = excluded.status, updated_at = excluded.updated_at
                    """,
                    (user["id"], lesson_id, term, status, utc_now()),
                )
                conn.commit()
        return RedirectResponse(f"/lessons/{lesson_id}#vocab", status_code=303)

    @app.post("/lessons/{lesson_id}/practice")
    async def practice_post(request: Request, lesson_id: str):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        form = await read_form(request)
        kind = str(form.get("kind", ""))
        if lesson_by_id(lesson_id) and check_csrf(session, str(form.get("csrf", ""))) and kind in {"speaking", "writing"}:
            with connect() as conn:
                conn.execute(
                    "INSERT INTO practice_events (user_id, kind, lesson_id, created_at) VALUES (?, ?, ?, ?)",
                    (user["id"], kind, lesson_id, utc_now()),
                )
                conn.commit()
        return RedirectResponse(f"/lessons/{lesson_id}#{kind}", status_code=303)

    def activity_rows(kind: str) -> list[dict]:
        rows = []
        for lesson in published_lessons():
            if kind == "vocab":
                rows.append({"lesson": lesson, "count": len(lesson["vocab"])})
            elif kind == "listening":
                rows.append({"lesson": lesson, "count": len(lesson["listening"]["lines"])})
            elif kind == "math":
                if lesson["math"]:
                    rows.append({"lesson": lesson, "count": 1})
            else:
                rows.append({"lesson": lesson, "count": 1})
        return rows

    @app.get("/vocab")
    def vocab_page(request: Request):
        session, _new = session_of(request)
        return render(request, "activities.html", session, {"kind": "vocab", "rows": activity_rows("vocab")})

    @app.get("/listening")
    def listening_page(request: Request):
        session, _new = session_of(request)
        return render(request, "activities.html", session, {"kind": "listening", "rows": activity_rows("listening")})

    @app.get("/speaking")
    def speaking_page(request: Request):
        session, _new = session_of(request)
        return render(request, "activities.html", session, {"kind": "speaking", "rows": activity_rows("speaking")})

    @app.get("/reading")
    def reading_page(request: Request):
        session, _new = session_of(request)
        return render(request, "activities.html", session, {"kind": "reading", "rows": activity_rows("reading")})

    @app.get("/math")
    def math_page(request: Request):
        session, _new = session_of(request)
        return render(request, "activities.html", session, {"kind": "math", "rows": activity_rows("math")})

    @app.get("/mistakes")
    def mistakes_page(request: Request):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        with connect() as conn:
            rows = conn.execute(
                "SELECT lesson_id, item_id, status, times_wrong FROM mistakes WHERE user_id = ? ORDER BY status, times_wrong DESC",
                (user["id"],),
            ).fetchall()
        view = []
        for row in rows:
            lesson = lesson_by_id(row["lesson_id"])
            question = next((item for item in (lesson["quiz"] if lesson else []) if item["id"] == row["item_id"]), None)
            if question:
                view.append({**dict(row), "question": question, "title_zh": lesson["title_zh"], "title_en": lesson["title_en"]})
        return render(request, "mistakes.html", session, {"items": view})

    @app.post("/mistakes/review")
    async def mistakes_review(request: Request):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        form = await read_form(request)
        if check_csrf(session, str(form.get("csrf", ""))):
            with connect() as conn:
                conn.execute(
                    """
                    UPDATE mistakes SET status = 'reviewed', updated_at = ?
                    WHERE user_id = ? AND lesson_id = ? AND item_id = ?
                    """,
                    (utc_now(), user["id"], str(form.get("lesson_id", "")), str(form.get("item_id", ""))),
                )
                conn.commit()
        return RedirectResponse("/mistakes", status_code=303)

    @app.get("/progress")
    def progress_page(request: Request):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        with connect() as conn:
            snapshot = progress_snapshot(conn, user["id"])
        return render(request, "progress.html", session, {"snapshot": snapshot})

    @app.get("/journal")
    def journal_page(request: Request):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        start = today() - timedelta(days=13)
        with connect() as conn:
            rows = conn.execute(
                "SELECT day, minutes, correct, incorrect FROM daily_logs WHERE user_id = ? AND day >= ? ORDER BY day",
                (user["id"], start.isoformat()),
            ).fetchall()
        return render(request, "journal.html", session, {"logs": [dict(row) for row in rows], "error": ""})

    @app.post("/journal")
    async def journal_post(request: Request):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        form = await read_form(request)
        if not check_csrf(session, str(form.get("csrf", ""))):
            return RedirectResponse("/journal", status_code=303)
        try:
            minutes = int(form.get("minutes", "0"))
        except ValueError:
            minutes = -1
        if not 0 <= minutes <= 240:
            with connect() as conn:
                rows = conn.execute(
                    "SELECT day, minutes, correct, incorrect FROM daily_logs WHERE user_id = ? ORDER BY day DESC LIMIT 14",
                    (user["id"],),
                ).fetchall()
            return render(request, "journal.html", session, {"logs": [dict(row) for row in rows], "error": "invalid"}, status_code=400)
        with connect() as conn:
            add_daily(conn, user["id"], today().isoformat(), minutes, 0, 0)
            conn.commit()
        return RedirectResponse("/journal", status_code=303)

    @app.get("/tutor")
    def tutor_page(request: Request):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        return render(request, "tutor.html", session, {"answer": None})

    @app.post("/tutor")
    async def tutor_post(request: Request):
        session, _new = session_of(request)
        user, redirect = require_user(request, session)
        if redirect:
            return redirect
        form = await read_form(request)
        if not check_csrf(session, str(form.get("csrf", ""))):
            return render(request, "tutor.html", session, {"answer": None, "error": "csrf"}, status_code=400)
        message = str(form.get("message", ""))[:500]
        result = tutor.reply(message, lang_of(request))
        with connect() as conn:
            conn.execute(
                "INSERT INTO tutor_logs (user_id, mode, reason, char_count, created_at) VALUES (?, ?, ?, ?, ?)",
                (user["id"], result["mode"], result["reason"], len(message), utc_now()),
            )
            conn.commit()
        return render(request, "tutor.html", session, {"answer": result})

    @app.get("/sources")
    def sources_page(request: Request):
        session, _new = session_of(request)
        with connect() as conn:
            rows = conn.execute(
                "SELECT source_id, title, url, publisher, date_type, date_value, scope, maps_to, constraint_note FROM sources ORDER BY source_id"
            ).fetchall()
        return render(request, "sources.html", session, {"sources": [dict(row) for row in rows]})

    @app.get("/ops")
    def ops_page(request: Request):
        session, _new = session_of(request)
        return render(
            request,
            "ops.html",
            session,
            {
                "video": VIDEO_LAB,
                "characters": CHARACTERS,
                "ai_stop": tutor.ai_stop_active(),
                "published": len(published_lessons()),
                "outline_days": sum(1 for row in SYLLABUS if row["status"] == "outline"),
            },
        )

    return app


def main() -> None:
    import uvicorn

    host = os.environ.get("ACADEMY_HOST", "127.0.0.1")
    port = int(os.environ.get("ACADEMY_PORT", "8787"))
    uvicorn.run(create_app(), host=host, port=port)


if __name__ == "__main__":
    main()
