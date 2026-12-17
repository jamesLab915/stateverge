#!/usr/bin/env python3
"""Retry schedule for uploaded_private packages that failed publishAt update."""
from __future__ import annotations

import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

_SCRIPTS = Path(__file__).resolve().parent.parent
for p in (_SCRIPTS, Path(__file__).resolve().parent):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from agents.config_loader import load_config  # noqa: E402
from agents.youtube_scheduler import (  # noqa: E402
    schedule_one_package,
    to_youtube_publish_at,
)

# Remaining slots from 2026-06-13 plan (America/New_York)
RETRY = [
    ("city_lights", "2026-06-13", "07:00"),
    ("sv_light_signature", "2026-06-13", "13:00"),
]
TZ = "America/New_York"


def main() -> int:
    cfg = load_config(None)
    root = Path(str(cfg["review_queue_dir"]))
    tz = ZoneInfo(TZ)
    ok = 0
    for slug, day_s, time_s in RETRY:
        hour, minute = (int(x) for x in time_s.split(":"))
        local_day = date.fromisoformat(day_s)
        dt_local = datetime(local_day.year, local_day.month, local_day.day, hour, minute, tzinfo=tz)
        dt_utc = dt_local.astimezone(ZoneInfo("UTC"))
        slot = {
            "song_slug": slug,
            "date": day_s,
            "time": time_s,
            "slot": time_s,
            "timezone": TZ,
            "scheduled_publish_at": dt_utc.isoformat(),
            "scheduled_publish_at_youtube": to_youtube_publish_at(dt_utc),
        }
        res = schedule_one_package(root / slug, slot_plan=slot, cfg=cfg, dry_run=False)
        print(res)
        if res.get("status") == "scheduled":
            ok += 1
    print(f"OK: {ok}/{len(RETRY)} scheduled")
    return 0 if ok == len(RETRY) else 1


if __name__ == "__main__":
    raise SystemExit(main())
