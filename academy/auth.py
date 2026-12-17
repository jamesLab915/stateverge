"""Password hashing and session cookies. No third-party crypto package."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

from academy.db import ROOT, connect

SESSION_DAYS = 14


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def today() -> date:
    return datetime.now(timezone.utc).date()


def _secret() -> str:
    env = os.environ.get("ACADEMY_SESSION_SECRET", "").strip()
    if env:
        return env
    path = ROOT / "var" / "session.key"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    value = secrets.token_hex(32)
    path.write_text(value, encoding="utf-8")
    os.chmod(path, 0o600)
    return value


def hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
    return salt, digest.hex()


def create_user(email: str, password: str, display_name: str) -> str:
    email = email.strip().lower()
    display_name = display_name.strip() or email.split("@")[0]
    if "@" not in email or len(password) < 8:
        raise ValueError("invalid_credentials")
    salt, digest = hash_password(password)
    user_id = uuid.uuid4().hex
    target = (today() + timedelta(days=30)).isoformat()
    with connect() as conn:
        try:
            conn.execute(
                "INSERT INTO users (id, email, salt, password_hash, display_name, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, email, salt, digest, display_name[:80], utc_now()),
            )
        except sqlite3.IntegrityError as exc:
            raise ValueError("email_taken") from exc
        conn.execute(
            """
            INSERT INTO profiles (
                user_id, days_per_week, minutes_per_day, target_track, target_date,
                esl_level, math_band, plan_saved, updated_at
            ) VALUES (?, 5, 60, 'survival', ?, NULL, NULL, 0, ?)
            """,
            (user_id, target, utc_now()),
        )
        conn.commit()
    return user_id


def authenticate(email: str, password: str) -> str | None:
    email = email.strip().lower()
    with connect() as conn:
        row = conn.execute("SELECT id, salt, password_hash FROM users WHERE email = ?", (email,)).fetchone()
    if row is None:
        return None
    _salt, digest = hash_password(password, row["salt"])
    if not hmac.compare_digest(digest, row["password_hash"]):
        return None
    return row["id"]


def user_by_id(user_id: str) -> sqlite3.Row | None:
    with connect() as conn:
        return conn.execute(
            """
            SELECT u.id, u.email, u.display_name, p.days_per_week, p.minutes_per_day,
                   p.target_track, p.target_date, p.esl_level, p.math_band, p.plan_saved
            FROM users u JOIN profiles p ON p.user_id = u.id
            WHERE u.id = ?
            """,
            (user_id,),
        ).fetchone()


def sign_session(payload: dict[str, Any]) -> str:
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()
    sig = hmac.new(_secret().encode(), body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def read_session(token: str | None) -> dict[str, Any]:
    if not token or "." not in token:
        return {}
    body, sig = token.rsplit(".", 1)
    expected = hmac.new(_secret().encode(), body.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        return {}
    try:
        data = json.loads(base64.urlsafe_b64decode(body.encode()))
    except (json.JSONDecodeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def fresh_session(user_id: str | None = None) -> dict[str, Any]:
    payload: dict[str, Any] = {"csrf": secrets.token_hex(16)}
    if user_id:
        payload["uid"] = user_id
    return payload
