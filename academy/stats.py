"""Accuracy, weak topics, and level progress from recorded attempts."""

from __future__ import annotations

import sqlite3

from academy.curriculum import LEVELS, published_lessons


def progress_snapshot(conn: sqlite3.Connection, user_id: str) -> dict:
    totals = conn.execute(
        "SELECT COALESCE(SUM(correct),0) AS correct, COALESCE(SUM(incorrect),0) AS incorrect FROM daily_logs WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    correct = int(totals["correct"])
    incorrect = int(totals["incorrect"])
    graded = correct + incorrect
    topics = []
    weak = []
    rows = conn.execute(
        """
        SELECT topic, SUM(correct) AS correct, COUNT(*) AS attempts
        FROM attempts WHERE user_id = ?
        GROUP BY topic
        ORDER BY topic
        """,
        (user_id,),
    ).fetchall()
    for row in rows:
        attempts = int(row["attempts"])
        topic_correct = int(row["correct"])
        accuracy = topic_correct / attempts if attempts else 0
        item = {
            "topic": row["topic"],
            "attempts": attempts,
            "correct": topic_correct,
            "accuracy": accuracy,
            "weak": False,
        }
        topics.append(item)
        if attempts >= 2 and accuracy < 0.7:
            item["weak"] = True
            weak.append(item)
    completed = {
        row["lesson_id"]
        for row in conn.execute(
            "SELECT lesson_id FROM plan_items WHERE user_id = ? AND status = 'completed'",
            (user_id,),
        )
    }
    # Lessons completed outside the plan are still stored as plan rows.
    levels = []
    for level, label in LEVELS.items():
        published = [lesson for lesson in published_lessons() if lesson["level"] == level]
        done = [lesson for lesson in published if lesson["id"] in completed]
        levels.append(
            {
                "level": level,
                "label_zh": label["zh"],
                "label_en": label["en"],
                "done": len(done),
                "total": len(published),
            }
        )
    return {
        "correct": correct,
        "incorrect": incorrect,
        "accuracy": (correct / graded) if graded else None,
        "topics": topics,
        "weak": weak,
        "levels": levels,
        "completed_ids": completed,
    }


def add_daily(conn: sqlite3.Connection, user_id: str, day: str, minutes: int, correct: int, incorrect: int) -> None:
    conn.execute(
        """
        INSERT INTO daily_logs (user_id, day, minutes, correct, incorrect)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(user_id, day) DO UPDATE SET
            minutes = daily_logs.minutes + excluded.minutes,
            correct = daily_logs.correct + excluded.correct,
            incorrect = daily_logs.incorrect + excluded.incorrect
        """,
        (user_id, day, minutes, correct, incorrect),
    )
