#!/usr/bin/env python3
"""Apply Public Domain Classic publish schedule (1 MV/day, separate YouTube channel)."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCHEDULE = REPO / "config" / "stateverge_public_domain_classic_publish_schedule.json"
PIPELINE_CONFIG = Path("/Volumes/SV_CACHE/stateverge_public_domain_classic_channel_auto/config.json")
INSTALL_SCHEDULE = PIPELINE_CONFIG.parent / "install_pd_classic_mv_schedule.py"


def main() -> int:
    sched = json.loads(SCHEDULE.read_text(encoding="utf-8"))
    start = date.fromisoformat(str(sched["start_date"]))
    day_num = max(1, (date.today() - start).days + 1)
    steady = int(sched.get("steady_state_per_day") or 1)
    singles_start = int(sched.get("singles_start_day") or 1)

    count = steady if day_num >= singles_start else 0
    singles_enabled = count > 0
    note = f"day {day_num} — {count} public domain cover MV/day (separate channel)"

    if not PIPELINE_CONFIG.is_file():
        print(f"WARN: pipeline config missing — run bootstrap first: {PIPELINE_CONFIG}", file=sys.stderr)
        return 2

    cfg = json.loads(PIPELINE_CONFIG.read_text(encoding="utf-8"))
    old = int(cfg.get("daily_publish_count") or 0)
    cfg["daily_publish_count"] = count
    cfg["singles_publish_enabled"] = singles_enabled
    cfg["publish_ramp_day"] = day_num
    cfg["publish_ramp_note"] = note
    cfg["publish_schedule_json"] = str(SCHEDULE)
    slots = list(sched.get("daily_slots_local_et") or ["20:00"])
    cfg["daily_publish_schedule_local"] = slots[:count] if count else []
    PIPELINE_CONFIG.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Day {day_num}: daily_publish_count {old} → {count}")
    print(f"singles_publish_enabled={singles_enabled} ({note})")
    print(f"Schedule slots: {cfg.get('daily_publish_schedule_local')}")

    if INSTALL_SCHEDULE.is_file() and count > 0:
        r = subprocess.run([sys.executable, str(INSTALL_SCHEDULE), "--apply"], capture_output=True, text=True)
        print(r.stdout or r.stderr or "")
    elif count == 0:
        print("LaunchAgent unchanged (0 uploads today)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
