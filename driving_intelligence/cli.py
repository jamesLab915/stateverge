"""CLI: python -m driving_intelligence scan|analyze|routes|opportunities|make|qc|status"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_SRC = _REPO / "src"
for p in (_REPO, _SRC):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from driving_intelligence.config import load_config, output_dir
from driving_intelligence.memory import DrivingMemory
from driving_intelligence.pipeline import (
    analyze,
    build_opps,
    build_routes,
    make_auto,
    scan,
    status_payload,
)


def _print(obj) -> None:
    print(json.dumps(obj, indent=2, ensure_ascii=False, default=str))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="StateVerge Driving Intelligence V3")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_scan = sub.add_parser("scan")
    p_scan.add_argument("--limit", type=int, default=None)

    p_an = sub.add_parser("analyze")
    p_an.add_argument("--limit", type=int, default=None)
    p_an.add_argument("--force", action="store_true")

    sub.add_parser("routes")
    sub.add_parser("opportunities")

    p_make = sub.add_parser("make")
    p_make.add_argument("--auto", action="store_true")
    p_make.add_argument("--scan-limit", type=int, default=None)
    p_make.add_argument("--analyze-limit", type=int, default=None)

    p_qc = sub.add_parser("qc")
    p_qc.add_argument("--path", type=Path, default=None)

    sub.add_parser("status")

    args = ap.parse_args(argv)
    cfg = load_config()
    mem = DrivingMemory()

    if args.cmd == "scan":
        _print(scan(cfg, limit=args.limit, mem=mem))
        return 0
    if args.cmd == "analyze":
        _print(analyze(cfg, limit=args.limit, force=args.force, mem=mem))
        return 0
    if args.cmd == "routes":
        _print(build_routes(mem))
        return 0
    if args.cmd == "opportunities":
        opps = build_opps(mem)
        _print({"n": len(opps), "top": opps[:5]})
        return 0
    if args.cmd == "make":
        if not args.auto:
            print("use: python -m driving_intelligence make --auto", file=sys.stderr)
            return 2
        out = make_auto(cfg, scan_limit=args.scan_limit, analyze_limit=args.analyze_limit)
        _print({k: out.get(k) for k in (
            "DRIVING_V3_MVP", "run_id", "PRODUCTION_LINEAGE_ID", "SELECTED ROUTE",
            "FINAL DURATION", "QC RESULT", "final", "output_dir", "error",
            "FAILED MODULES", "FALLBACKS USED",
        ) if k in out or True})
        return 0 if out.get("DRIVING_V3_MVP") in ("PASS", "WARNING") and Path(str(out.get("final") or "")).is_file() else 1
    if args.cmd == "qc":
        from driving_intelligence.editor.qc import run_qc

        dest = args.path or (output_dir(cfg) / "final.mp4")
        plan_path = output_dir(cfg) / "edit_plan.json"
        plan = json.loads(plan_path.read_text()) if plan_path.is_file() else {"shots": []}
        _print(run_qc(dest=dest, edit_plan=plan, gps_status="UNKNOWN"))
        return 0
    if args.cmd == "status":
        _print(status_payload(mem))
        return 0
    return 2
