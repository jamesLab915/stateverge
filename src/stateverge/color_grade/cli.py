"""CLI: python -m stateverge.color_grade"""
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

from agents.color_grade import (  # noqa: E402
    DEFAULT_CONFIG,
    apply_resolve_apple_log_rcm,
    discover_videos,
    load_config,
    load_presets,
    probe_resolve,
    run_color_grade,
    setup_logging,
)


def build_parser() -> argparse.ArgumentParser:
    cfg = load_config()
    presets = load_presets()
    preset_choices = sorted(presets.keys())

    p = argparse.ArgumentParser(
        prog="stateverge.color_grade",
        description="StateVerge — Apple Log / ProRes Log → Rec.709 (DaVinci Resolve or ffmpeg fallback)",
    )
    p.add_argument("--input", "-i", type=Path, help="Video file or folder")
    p.add_argument(
        "--preset",
        "-p",
        default=str(cfg.get("default_preset") or "skyline_sunset"),
        choices=preset_choices,
        help="Color grade preset",
    )
    p.add_argument("--batch", action="store_true", help="Process all .mov/.mp4 under --input folder")
    p.add_argument("--force", action="store_true", help="Overwrite existing graded outputs")
    p.add_argument("--dry-run", action="store_true", help="List files that would be graded; no writes")
    p.add_argument("--ffmpeg-only", action="store_true", help="Skip DaVinci Resolve; use ffmpeg only")
    p.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="config/color_grade.json")
    p.add_argument(
        "--output-root",
        type=Path,
        default=None,
        help="Output directory (default: /Volumes/SV_TRANSFER/graded)",
    )
    p.add_argument("--json", action="store_true", help="Print machine-readable summary")
    p.add_argument("--probe-resolve", action="store_true", help="Check DaVinci Resolve API and exit")
    p.add_argument(
        "--setup-apple-log-rcm",
        action="store_true",
        help="Configure Resolve project color management (Apple Log → Rec.709) and exit",
    )
    p.add_argument(
        "--project",
        default="SV_AppleLog_RCM",
        help="Resolve project name for --setup-apple-log-rcm (default: SV_AppleLog_RCM)",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    log_path = _CODE_ROOT / str(load_config(args.config).get("log_file") or "logs/color_grade.log")
    setup_logging(log_path)

    if args.probe_resolve:
        status = probe_resolve()
        print(json.dumps(status, indent=2))
        return 0 if status.get("resolve_connected") else 1

    if args.setup_apple_log_rcm:
        status = probe_resolve()
        if not status.get("resolve_connected"):
            print(json.dumps({"ok": False, "error": "resolve_not_connected", "status": status}, indent=2))
            return 1
        cfg = load_config(args.config)
        _CODE_ROOT.joinpath("scripts/davinci_studio").mkdir(parents=True, exist_ok=True)
        studio = str(_CODE_ROOT / "scripts" / "davinci_studio")
        if studio not in sys.path:
            sys.path.insert(0, studio)
        try:
            import DaVinciResolveScript as dvr  # type: ignore[import-not-found]
            from resolve_bridge import open_or_create_resolve_project, sanitize_resolve_name  # type: ignore[import-not-found]
        except ImportError as exc:
            print(json.dumps({"ok": False, "error": f"import_failed:{exc}"}, indent=2))
            return 1
        resolve = dvr.scriptapp("Resolve")
        pm = resolve.GetProjectManager()
        project_name = sanitize_resolve_name(args.project)
        warnings: list[str] = []
        project, meta = open_or_create_resolve_project(pm, project_name, warnings)
        if project is None:
            print(json.dumps({"ok": False, "error": "project_create_failed", "meta": meta}, indent=2))
            return 1
        result = apply_resolve_apple_log_rcm(project, cfg)
        payload = {"ok": result.get("ok"), "project": project_name, "meta": meta, "rcm": result, "warnings": warnings}
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        if result.get("ok"):
            print(
                "\nResolve 已配置 Apple Log 色彩管理：\n"
                "  输入  Rec.2020 + Apple Log\n"
                "  输出  Rec.709 + Gamma 2.4\n"
                "  Tone Mapping = OFF\n\n"
                "之后直接跑调色即可，无需手动加 CST 节点：\n"
                "  PYTHONPATH=src python3 -m stateverge.color_grade_agent --input \"你的素材.MOV\" --force"
            )
        return 0 if result.get("ok") else 1

    if not args.input:
        print("--input is required unless using --probe-resolve or --setup-apple-log-rcm", file=sys.stderr)
        return 2

    input_path = args.input.expanduser().resolve()
    if not input_path.exists():
        print(f"input not found: {input_path}", file=sys.stderr)
        return 1

    if input_path.is_file():
        batch = False
    else:
        batch = bool(args.batch)
        if not batch:
            print("input is a directory; pass --batch to grade all videos", file=sys.stderr)
            return 1

    try:
        result = run_color_grade(
            input_path=input_path,
            preset_id=args.preset,
            batch=batch,
            force=args.force,
            dry_run=args.dry_run,
            prefer_resolve=not args.ffmpeg_only,
            config_path=args.config,
            output_root=args.output_root,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    else:
        for job in result.jobs:
            print(f"{job.status:8}  {job.input_path.name}  →  {job.output_path.name}")
        print(f"\nok={result.succeeded} skipped={result.skipped} failed={result.failed}")

    return 1 if result.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
