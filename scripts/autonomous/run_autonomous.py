#!/usr/bin/env python3
"""Thin wrapper: scripts/autonomous/run_autonomous.py → stateverge.autonomous"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
_SRC = _REPO / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from stateverge.autonomous.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
