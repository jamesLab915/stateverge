"""CLI: python -m stateverge.color_grade_agent"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_CODE_ROOT = Path(__file__).resolve().parents[3]
for p in (_CODE_ROOT, _CODE_ROOT / "src"):
    s = str(p)
    if s not in sys.path:
        sys.path.insert(0, s)

from agents.color_grade import load_presets, probe_resolve  # noqa: E402
from agents.color_grade_agent import (  # noqa: E402
    AGENT_CONFIG,
    load_agent_config,
    run_batch_agent,
    run_color_grade_agent,
)
from agents.color_grade_analyze import analyze_scene  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    agent_cfg = load_agent_config()
    presets = load_presets()
    choices = sorted(presets.keys())

    p = argparse.ArgumentParser(
        prog="stateverge.color_grade_agent",
        description="Top-tier colorist agent: analyze → 5-node pipeline → grade → QC → report",
    )
    p.add_argument("--input", "-i", type=Path, required=True, help="Video file or folder")
    p.add_argument("--preset", "-p", choices=choices, default=None, help="Override auto preset")
    p.add_argument("--batch", action="store_true", help="Process folder")
    p.add_argument("--analyze-only", action="store_true", help="Scene analysis only, no grade")
    p.add_argument("--dry-run", action="store_true", help="Plan pipeline without encoding")
    p.add_argument("--force", action="store_true", help="Overwrite existing outputs")
    p.add_argument("--ffmpeg-only", action="store_true", help="Skip DaVinci Resolve")
    p.add_argument("--config", type=Path, default=AGENT_CONFIG, help="color_grade_agent.json")
    p.add_argument("--output-root", type=Path, default=None)
    p.add_argument("--json", action="store_true", help="Machine-readable output")
    p.add_argument("--probe-resolve", action="store_true", help="Check Resolve API")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.probe_resolve:
        status = probe_resolve()
        print(json.dumps(status, indent=2))
        return 0 if status.get("resolve_connected") else 1

    path = args.input.expanduser().resolve()
    if not path.exists():
        print(f"not found: {path}", file=sys.stderr)
        return 1

    if args.analyze_only:
        if path.is_dir():
            from agents.color_grade import discover_videos

            files = discover_videos(path, preset_ids=set(load_presets().keys()))
            results = [analyze_scene(f, agent_cfg=load_agent_config(args.config)).to_dict() for f in files]
        else:
            results = analyze_scene(path, agent_cfg=load_agent_config(args.config)).to_dict()
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return 0

    if path.is_dir():
        if not args.batch:
            print("directory input requires --batch", file=sys.stderr)
            return 2
        jobs = run_batch_agent(
            path,
            preset_id=args.preset,
            force=args.force,
            dry_run=args.dry_run,
            prefer_resolve=not args.ffmpeg_only,
            agent_config_path=args.config,
            output_root=args.output_root,
        )
        payload = [j.to_dict() for j in jobs]
    else:
        job = run_color_grade_agent(
            path,
            preset_id=args.preset,
            force=args.force,
            dry_run=args.dry_run,
            prefer_resolve=not args.ffmpeg_only,
            agent_config_path=args.config,
            output_root=args.output_root,
        )
        payload = job.to_dict()

    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        if isinstance(payload, list):
            for j in payload:
                print(f"{j['status']:8}  {Path(j['input']).name}  →  {j.get('preset_id')}  {j.get('output')}")
        else:
            print(f"status:   {payload['status']}")
            print(f"preset:   {payload.get('preset_id')}")
            print(f"output:   {payload.get('output')}")
            if payload.get("report_path"):
                print(f"report:   {payload['report_path']}")
            if payload.get("plan"):
                print("pipeline:")
                for n in payload["plan"].get("nodes") or []:
                    print(f"  - {n.get('id')}: {n.get('role')}")

    failed = 0
    if isinstance(payload, list):
        failed = sum(1 for j in payload if j.get("status") == "failed")
    elif payload.get("status") == "failed":
        failed = 1
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
