#!/usr/bin/env python3
"""Apply v2 publish schedule to EN MV pipeline (James-SV / Fiona-SV, default 1/day)."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCHEDULE = REPO / "config" / "stateverge_music_en_publish_schedule.json"
PIPELINE_CONFIG = Path("/Volumes/SV_CACHE/stateverge_music_channel_auto/config.json")
INSTALL_SCHEDULE = PIPELINE_CONFIG.parent / "install_music_mv_schedule.py"


def main() -> int:
    sched = json.loads(SCHEDULE.read_text(encoding="utf-8"))
    start = date.fromisoformat(str(sched["start_date"]))
    today = date.today()
    day_num = max(1, (today - start).days + 1)
    steady = int(sched.get("steady_state_per_day") or 1)
    singles_start = int(sched.get("singles_start_day") or 1)
    week1_singles = bool(sched.get("week1_singles_publish"))

    count = 0
    note = "week1 — singles paused (flagship compilation focus)"
    singles_enabled = False

    if day_num >= singles_start:
        count = steady
        singles_enabled = True
        note = f"day {day_num}/100 — {steady} James/Fiona MV/day"
    elif week1_singles:
        count = steady
        singles_enabled = True
        for row in sched.get("week1_plan") or []:
            if int(row.get("day") or 0) == day_num:
                note = str(row.get("note") or row.get("task") or note)
                break
        note = f"day {day_num} week1 — {count} MV/day ({note})"
    else:
        for row in sched.get("week1_plan") or []:
            if int(row.get("day") or 0) == day_num:
                note = str(row.get("note") or row.get("task") or note)
                break

    cfg = json.loads(PIPELINE_CONFIG.read_text(encoding="utf-8"))
    old = int(cfg.get("daily_publish_count") or 0)
    cfg["daily_publish_count"] = count
    cfg["singles_publish_enabled"] = singles_enabled
    cfg["publish_schedule_version"] = sched.get("version") or "v2"
    cfg["publish_ramp_start_date"] = str(sched["start_date"])
    cfg["publish_ramp_day"] = day_num
    cfg["publish_ramp_note"] = note
    cfg["publish_schedule_json"] = str(SCHEDULE)
    cfg["quality_review"] = sched.get("quality_review") or {}

    slots = list(sched.get("daily_slots_local_et") or ["18:00", "21:00", "01:00"])
    cfg["daily_publish_schedule_local"] = slots[: max(count, 0)] if count else []

    PIPELINE_CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Day {day_num}: daily_publish_count {old} → {count}")
    print(f"singles_publish_enabled={singles_enabled} ({note})")
    print(f"Schedule slots: {cfg.get('daily_publish_schedule_local')}")

    if INSTALL_SCHEDULE.is_file() and count > 0:
        r = subprocess.run([sys.executable, str(INSTALL_SCHEDULE), "--apply"], capture_output=True, text=True)
        print(r.stdout or r.stderr or "")
    elif count == 0:
        print("LaunchAgent unchanged (0 singles — Week 1 compilation mode)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
