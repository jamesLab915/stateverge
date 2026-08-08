"""CLI for StateVerge Autonomous OS."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Ensure src on path when run as script
_SRC = Path(__file__).resolve().parents[2]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from stateverge.autonomous.config import load_config
from stateverge.autonomous.orchestrator import Orchestrator


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="StateVerge NYC Driving Autonomous OS")
    ap.add_argument("--config", type=Path, default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("once", help="Run one orchestrator cycle")
    p_loop = sub.add_parser("loop", help="Run forever")
    p_loop.add_argument("--sleep-sec", type=float, default=120.0)
    sub.add_parser("status", help="Print system_status.json")
    sub.add_parser("init", help="Init DB + strategy memory + status")

    args = ap.parse_args(argv)
    cfg = load_config(args.config) if args.config else load_config()
    orch = Orchestrator(cfg)

    if args.cmd == "init":
        st = orch.write_status()
        print(json.dumps(st, indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "status":
        st = orch.write_status()
        print(json.dumps(st, indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "once":
        out = orch.cycle()
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0 if out.get("ok") else 1
    if args.cmd == "loop":
        orch.run_forever(sleep_sec=float(args.sleep_sec))
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
