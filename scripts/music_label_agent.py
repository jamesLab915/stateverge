#!/usr/bin/env python3
"""Autonomous Music Label V2.1 CLI."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from agents.music_label_agent.orchestrator import run_once, status_snapshot  # noqa: E402
from agents.music_label_agent.paths import REPORTS_DIR, ensure_dirs  # noqa: E402
from agents.music_label_agent.validate_v21 import run_validation  # noqa: E402
from agents.music_label_agent.youtube_experiment import (  # noqa: E402
    fetch_youtube_feedback,
    import_analytics_file,
)


def cmd_once(args: argparse.Namespace) -> int:
    report = run_once(seed=args.seed, skip_render=args.skip_render)
    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    return 0 if report.get("status") in ("complete", "evaluated") else 1


def cmd_status(_: argparse.Namespace) -> int:
    snap = status_snapshot()
    print(json.dumps(snap, indent=2, ensure_ascii=False, default=str))
    return 0


def cmd_validate_v21(args: argparse.Namespace) -> int:
    report = run_validation(
        render_top_n=args.render_top_n,
        simulated_analytics=not args.live_analytics,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    return 0 if report.get("status") == "complete" else 1


def cmd_import_youtube(args: argparse.Namespace) -> int:
    path = Path(args.file).expanduser()
    imported = import_analytics_file(path, simulated=args.simulated)
    print(json.dumps({"imported": len(imported), "rows": imported}, indent=2, default=str))
    return 0


def cmd_youtube_feedback(_: argparse.Namespace) -> int:
    result = fetch_youtube_feedback()
    print(json.dumps(result, indent=2, default=str))
    return 0 if result.get("status") == "ok" else 1


def main(argv: list[str] | None = None) -> int:
    ensure_dirs()
    ap = argparse.ArgumentParser(description="StateVerge Autonomous Music Label V2.1")
    sub = ap.add_subparsers(dest="command", required=True)

    p_once = sub.add_parser("once", help="Run one OBSERVE→LEARN cycle")
    p_once.add_argument("--seed", type=int, default=None)
    p_once.add_argument("--skip-render", action="store_true", help="Evaluate/match only")

    sub.add_parser("status", help="Show agent status + dashboard snapshot")

    p_v21 = sub.add_parser("validate-v21", help="Run V2.1 validation loop")
    p_v21.add_argument("--render-top-n", type=int, default=3, help="Full MV renders for top N (default 3)")
    p_v21.add_argument("--live-analytics", action="store_true", help="Use live YouTube API instead of simulated")

    p_imp = sub.add_parser("import-youtube", help="Import YouTube analytics CSV/JSON")
    p_imp.add_argument("file", help="Path to CSV or JSON analytics file")
    p_imp.add_argument("--simulated", action="store_true", help="Mark rows as simulated (no confirmed winners)")

    sub.add_parser("youtube-feedback", help="Fetch YouTube analytics via existing API adapter")

    ns = ap.parse_args(argv)
    if ns.command == "once":
        return cmd_once(ns)
    if ns.command == "status":
        return cmd_status(ns)
    if ns.command == "validate-v21":
        return cmd_validate_v21(ns)
    if ns.command == "import-youtube":
        return cmd_import_youtube(ns)
    if ns.command == "youtube-feedback":
        return cmd_youtube_feedback(ns)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
