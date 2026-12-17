"""Study-plan dates. Completed lessons stay; future rows are rebuilt."""

from __future__ import annotations

from datetime import date, timedelta

from academy.curriculum import lessons_for_track


def study_dates(start: date, days_per_week: int, until: date) -> list[date]:
    count = min(7, max(1, days_per_week))
    allowed = set(range(count))
    found: list[date] = []
    cursor = start
    while cursor <= until:
        if cursor.weekday() in allowed:
            found.append(cursor)
        cursor += timedelta(days=1)
    return found


def build_plan(
    *,
    track: str,
    start: date,
    until: date,
    days_per_week: int,
    minutes_per_day: int,
    completed: set[str],
) -> list[dict]:
    lessons = [lesson for lesson in lessons_for_track(track) if lesson["id"] not in completed]
    dates = study_dates(start, days_per_week, until)
    rows: list[dict] = []
    for lesson, scheduled in zip(lessons, dates):
        fit = "fits" if lesson["minutes"] <= minutes_per_day else "short"
        rows.append(
            {
                "lesson_id": lesson["id"],
                "scheduled_on": scheduled.isoformat(),
                "status": "planned",
                "fit": fit,
            }
        )
    return rows
