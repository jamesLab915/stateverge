"""Paths and constants. No secrets live here; future API keys come from env vars only."""
from __future__ import annotations

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
DATA_DIR = PACKAGE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
DEFAULT_DB_PATH = Path(os.environ.get("ELECTION_TRACKER_DB", DATA_DIR / "election_tracker.db"))
OUTPUT_DIR = PACKAGE_DIR / "output"
SAMPLES_DIR = OUTPUT_DIR / "samples"

# Default raw snapshot used by `seed` (directory name = retrieval date).
DEFAULT_SNAPSHOT = RAW_DIR / "2026-10-15"

CYCLE_2026 = 2026
GENERAL_ELECTION_2026 = "2026-11-03"   # 2 U.S.C. §7 / 3 U.S.C. §1: Tuesday after the first Monday in November

SENATE_SEATS = 100
SENATE_CONTROL = 51            # 50 + VP tie-break is shown as a note, not assumed
HOUSE_SEATS = 435
HOUSE_CONTROL = 218

BRAND = "STATEVERGE | AMERICA VOTES"
SLOGAN = "Every State. Every Race. Every Shift."

DATA_TYPES = ("OFFICIAL", "UNOFFICIAL", "POLLING", "FORECAST", "HISTORICAL")
