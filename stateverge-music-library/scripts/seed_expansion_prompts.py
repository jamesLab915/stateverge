#!/usr/bin/env python3
"""Seed cover prompts for the 60-song expansion batch (delegates to build_expansion_prompts_sql)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_expansion_prompts_sql import apply_db, write_sql

if __name__ == "__main__":
    write_sql()
    apply_db()
