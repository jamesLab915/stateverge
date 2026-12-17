#!/usr/bin/env python3
"""CLI for Public Domain Chinese Music V1."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from public_domain_music.pipeline import run_v1


def main() -> int:
    parser = argparse.ArgumentParser(description="StateVerge Public Domain Chinese Music V1")
    parser.add_argument("command", choices=["run-v1"], help="Run full V1 pipeline")
    parser.add_argument("--skip-suno", action="store_true", help="Skip Suno generation (QC only)")
    parser.add_argument("--dry-run", action="store_true", help="Build briefs/prompts only")
    args = parser.parse_args()

    if args.command == "run-v1":
        result = run_v1(skip_suno=args.skip_suno, dry_run=args.dry_run)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("status") in ("PASS", "WARNING") else 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
