#!/usr/bin/env python3
"""Trend Drive MV — Phase 1 pipeline (HDD on SV_BACKUP).

YouTube-style briefs → Suno prompts → driving POV MV render.

Examples::

    # Init HDD folders + seed style briefs:
    python3 scripts/trend_drive/run_pipeline.py init

    # Show plan (music / footage / briefs):
    python3 scripts/trend_drive/run_pipeline.py plan

    # YouTube trend research → data-driven style briefs (run BEFORE suno-generate):
    python3 scripts/trend_drive/run_pipeline.py research
    python3 scripts/trend_drive/run_pipeline.py research-apply

    # Suno + render (after research-apply):
    python3 scripts/trend_drive/run_pipeline.py gen-prompts
    python3 scripts/trend_drive/run_pipeline.py suno-generate

    # Render one MV (needs .mp3 in trend_drive/suno/):
    python3 scripts/trend_drive/run_pipeline.py render-one

    # Independent 100% differentiated catalog (does NOT touch suno_prompts.json):
    python3 scripts/trend_drive/run_pipeline.py research-ai
    python3 scripts/trend_drive/run_pipeline.py gen-catalog --brief phonk_highway --count 12
    # Operate ALL music channels from YouTube research:
    python3 scripts/trend_drive/run_pipeline.py research-orchestrate
    python3 scripts/trend_drive/run_pipeline.py monthly-produce
    python3 scripts/trend_drive/run_pipeline.py monthly-produce --execute-suno
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from agents.config_loader import load_config  # noqa: E402
from agents.music_channel import RenderOpts, render_batch, render_one  # noqa: E402
from agents.music_video_renderer import scan_music, scan_videos  # noqa: E402
from agents.trend_drive.paths import (  # noqa: E402
    CONFIG_PATH,
    TREND_DRIVE_ROOT,
    ensure_trend_drive_dirs,
    seed_style_briefs,
    trend_drive_paths,
)
from agents.trend_drive.brief_generator import apply_research_to_briefs  # noqa: E402
from agents.trend_drive.style_brief import (  # noqa: E402
    list_style_briefs,
    load_style_brief,
    write_suno_prompts_file,
)
from agents.trend_drive.song_catalog import (  # noqa: E402
    generate_catalog,
    write_catalog,
    write_catalog_suno_prompts,
)
from agents.trend_drive.music_research_orchestrator import (  # noqa: E402
    check_channel_readiness,
    list_music_channels,
    run_orchestrate_cycle,
)
from agents.trend_drive.monthly_music_production import run_monthly_production  # noqa: E402
from agents.trend_drive.suno_budget import budget_snapshot  # noqa: E402
from agents.trend_drive.youtube_research import run_ai_music_research, run_research  # noqa: E402

AUDIO_EXTS = {".mp3", ".m4a", ".wav", ".flac", ".aac"}
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv"}


def load_trend_config() -> dict:
    return load_config(CONFIG_PATH)


def cmd_init(_: argparse.Namespace) -> int:
    paths = ensure_trend_drive_dirs()
    copied = seed_style_briefs()
    print(f"root: {TREND_DRIVE_ROOT}")
    for name, p in paths.items():
        print(f"  {name}: {p}")
    if copied:
        print(f"seeded {len(copied)} style brief(s) to HDD")
    else:
        print("style briefs already present on HDD (or none in repo)")
    return 0


def _count_root_videos(root: Path, *, limit: int = 5000) -> int:
    if not root.is_dir():
        return 0
    n = 0
    for p in root.rglob("*"):
        if n >= limit:
            break
        if p.is_file() and p.suffix.lower() in VIDEO_EXTS and not p.name.startswith("._"):
            n += 1
    return n


def cmd_plan(_: argparse.Namespace) -> int:
    cfg = load_trend_config()
    paths = trend_drive_paths()
    briefs = list_style_briefs()
    music = scan_music(cfg["music_dir"])
    footage = scan_videos(cfg.get("video_sources") or [], root_only=cfg.get("video_sources_root_only") or [])

    latest_research = paths["research"] / "latest_research.json"
    latest_manifest = paths["research"] / "latest_briefs_manifest.json"

    print("Trend Drive MV — plan")
    print(f"  config: {CONFIG_PATH}")
    print(f"  hdd root: {paths['root']} (mounted={paths['root'].is_dir()})")
    print(f"  research: {latest_research} exists={latest_research.is_file()}")
    if latest_research.is_file():
        rep = json.loads(latest_research.read_text(encoding="utf-8"))
        print(f"    report_id: {rep.get('report_id')}")
        for line in rep.get("executive_summary") or []:
            print(f"    · {line}")
    print(f"  channel briefs manifest: {latest_manifest.is_file()}")
    print(f"  style briefs: {len(briefs)}")
    for p in briefs:
        b = load_style_brief(p)
        ch = b.get("primary_channel") or b.get("publish_channels") or ["?"]
        print(f"    - {b.get('id')}: {b.get('genre')} → {ch}")
    print(f"  suno tracks ready: {len(music)} under {cfg['music_dir']}")
    print(f"  footage (scan): {len(footage)} clips")
    for src in cfg.get("video_sources") or []:
        root = Path(str(src))
        print(f"    {src}: exists={root.is_dir()} sample_count={_count_root_videos(root, limit=2000)}")
    print(f"  render output: {cfg['output_dir']}")
    if not latest_research.is_file():
        print("\nNext: python3 scripts/trend_drive/run_pipeline.py research")
        print("      python3 scripts/trend_drive/run_pipeline.py research-apply")
    elif not music:
        print("\nNext: python3 scripts/trend_drive/run_pipeline.py gen-prompts")
        print("      python3 scripts/trend_drive/run_pipeline.py suno-generate")
    return 0


def cmd_research_ai(args: argparse.Namespace) -> int:
    token = Path(args.token).expanduser() if args.token else None
    report = run_ai_music_research(token_path=token)
    paths = report.get("_paths") or {}
    print("YouTube AI music research complete (independent track)")
    for k, v in paths.items():
        print(f"  {k}: {v}")
    for line in report.get("executive_summary") or []:
        print(f"  · {line}")
    if report.get("niche_scores"):
        print("\nTop AI niches:")
        for niche, data in list(report["niche_scores"].items())[:5]:
            print(f"  {niche}: score={data.get('avg_score')} samples={data.get('sample_count')}")
            for t in (data.get("top_titles") or [])[:2]:
                print(f"    - {t}")
    return 0


def cmd_gen_catalog(args: argparse.Namespace) -> int:
    ensure_trend_drive_dirs()
    catalog = generate_catalog(
        args.brief,
        count=int(args.count),
        seed=int(args.seed),
        independent=not args.continue_existing,
    )
    out = write_catalog(catalog)
    prompts = write_catalog_suno_prompts(catalog)
    print(f"Catalog: {out}")
    print(f"  tracks: {catalog['count']} | category: {catalog.get('output_category')}")
    print(f"  differentiation: unique combo, >={catalog['differentiation_policy']['min_axis_diff']}/6 axes differ per pair")
    print(f"Suno prompts (independent): {prompts}")
    for tr in catalog.get("tracks") or []:
        axes = tr.get("differentiation_axes") or {}
        print(f"  {tr['slot']:02d}. {tr['song_title']} @ {axes.get('bpm')} BPM · {axes.get('hook')}")
    return 0


def cmd_suno_catalog(args: argparse.Namespace) -> int:
    """Generate Suno tracks from differentiated catalog (separate from suno-ui batch)."""
    paths = trend_drive_paths()
    cat_path = Path(args.catalog).expanduser() if args.catalog else (
        paths["catalog"] / f"{args.brief}_{int(args.count)}.json"
    )
    if not cat_path.is_file():
        print(f"Catalog missing: {cat_path}")
        print(f"Run: python3 scripts/trend_drive/run_pipeline.py gen-catalog --brief {args.brief} --count {args.count}")
        return 1
    catalog = json.loads(cat_path.read_text(encoding="utf-8"))
    prompts = write_catalog_suno_prompts(catalog)
    import subprocess

    sys.path.insert(0, str(REPO / "scripts" / "suno"))
    from suno_env import apply_ui_defaults, suno_batch_cmd

    apply_ui_defaults()
    out_cat = catalog.get("output_category") or f"{catalog.get('category')}_diff"
    cmd = suno_batch_cmd(
        prompts_file=prompts,
        library_root=paths["suno"],
        repo_root=REPO,
        extra=["--only-category", out_cat],
    )
    print("Independent differentiated Suno batch:")
    print(" ".join(cmd))
    return subprocess.call(cmd)


def cmd_research(args: argparse.Namespace) -> int:
    token = Path(args.token).expanduser() if args.token else None
    report = run_research(token_path=token)
    paths = report.get("_paths") or {}
    print("YouTube research complete")
    for k, v in paths.items():
        print(f"  {k}: {v}")
    for line in report.get("executive_summary") or []:
        print(f"  · {line}")
    return 0


def cmd_research_apply(args: argparse.Namespace) -> int:
    manifest = apply_research_to_briefs(min_avg_score=float(args.min_score))
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    if args.gen_prompts:
        out = write_suno_prompts_file()
        print(f"Suno prompts → {out}")
    return 0


def cmd_gen_prompts(args: argparse.Namespace) -> int:
    ensure_trend_drive_dirs()
    seed_style_briefs()
    out = write_suno_prompts_file()
    entries = json.loads(out.read_text(encoding="utf-8"))
    print(f"wrote {len(entries)} Suno prompt(s) → {out}")
    if args.print_suno_cmd:
        paths = trend_drive_paths()
        print("\nSuno UI batch (default — submit + download in browser):")
        print("  python3 scripts/trend_drive/run_pipeline.py suno-generate")
        print("\nSuno API fallback (token issues possible):")
        print("  python3 scripts/trend_drive/run_pipeline.py suno-generate --api --headless")
    return 0


def cmd_render_one(args: argparse.Namespace) -> int:
    cfg = load_trend_config()
    opts = RenderOpts(lyrics="none", use_ai_inspiration=False, review_queue=bool(args.review_queue))
    music = Path(args.music).expanduser() if args.music else None
    result = render_one(cfg, music_path=music, opts=opts, allow_repeat=bool(args.allow_repeat))
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result.get("status") in ("ok", "rendered", "skipped", "resume_skipped") else 1


def cmd_research_orchestrate(args: argparse.Namespace) -> int:
    if args.check_only:
        for ch_id in list_music_channels():
            if args.channels and ch_id not in args.channels.split(","):
                continue
            snap = check_channel_readiness(ch_id)
            print(json.dumps(snap, indent=2, ensure_ascii=False))
        return 0

    ch_list = [c.strip() for c in args.channels.split(",") if c.strip()] if args.channels else None
    token = Path(args.token).expanduser() if args.token else None
    report = run_orchestrate_cycle(
        token_path=token,
        channels=ch_list,
        refresh_research=not args.no_research,
        apply_briefs=not args.no_apply,
        dispatch=not args.no_dispatch,
        render_limit_per_channel=int(args.render_limit),
        skip_render=bool(args.skip_render),
        force=bool(args.force),
    )
    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    dispatch = (report.get("phases") or {}).get("dispatch") or {}
    rendered = sum(1 for d in dispatch.values() if d.get("status") == "rendered")
    blocked = sum(1 for d in dispatch.values() if str(d.get("status", "")).startswith("blocked"))
    print(f"\nOrchestrator: {report.get('status')} | rendered={rendered} blocked={blocked}")
    print(f"Report: {report.get('report_path')}")
    return 0 if report.get("status") == "complete" else 1


def cmd_monthly_produce(args: argparse.Namespace) -> int:
    report = run_monthly_production(
        refresh_research=not args.no_research,
        execute_suno=bool(args.execute_suno),
        render=not args.skip_render,
        seed=args.seed,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    print(f"\nMonthly plan: {report.get('report_path')}")
    print(f"Suno queue: {report.get('phases', {}).get('suno_master_queue')}")
    snap = report.get("budget_after") or budget_snapshot()
    print(f"Credits planned={snap.get('total_planned_credits')} spent={snap.get('spent')} remaining={snap.get('remaining')}")
    return 0 if report.get("status") == "complete" else 1


def cmd_suno_budget(_: argparse.Namespace) -> int:
    print(json.dumps(budget_snapshot(), indent=2, ensure_ascii=False))
    return 0


def cmd_extend_audio(args: argparse.Namespace) -> int:
    from scripts.trend_drive.extend_audio_batch import extend_category

    cfg = load_trend_config()
    cat = args.category or "trend_phonk_highway"
    rows = extend_category(cfg, cat, limit=int(args.limit or 0))
    print(json.dumps({"extended": len(rows), "category": cat, "results": rows}, indent=2, ensure_ascii=False))
    return 0


def cmd_suno_ui(args: argparse.Namespace) -> int:
    """Suno browser UI batch — default: UI submit + UI download."""
    ensure_trend_drive_dirs()
    seed_style_briefs()
    write_suno_prompts_file()
    paths = trend_drive_paths()
    import subprocess

    sys.path.insert(0, str(REPO / "scripts" / "suno"))
    from suno_env import apply_ui_defaults, suno_batch_cmd

    apply_ui_defaults()
    extra = ["--only-category", args.category] if args.category else []
    cmd = suno_batch_cmd(
        prompts_file=paths["prompts"] / "suno_prompts.json",
        library_root=paths["suno"],
        repo_root=REPO,
        extra=extra,
    )
    print(" ".join(cmd))
    return subprocess.call(cmd)


def cmd_suno_generate(args: argparse.Namespace) -> int:
    """Generate music via Suno — defaults to UI batch; pass --api for API mode."""
    if args.list_credits or args.api:
        ensure_trend_drive_dirs()
        paths = trend_drive_paths()
        py = REPO / "scripts" / "suno" / "suno_auto_gen_dl.py"
        import subprocess

        if args.list_credits:
            return subprocess.call([sys.executable, str(py), "--list-credits"])
        prompts = write_suno_prompts_file()
        cmd = [
            sys.executable,
            str(py),
            "--prompts",
            str(prompts),
            "--out",
            str(paths["suno"]),
            "--model",
            args.model or os.environ.get("SUNO_MODEL", "chirp-v4"),
        ]
        if args.headless:
            cmd.append("--headless")
        if args.category:
            cmd.extend(["--category", args.category])
        print(" ".join(cmd))
        return subprocess.call(cmd)

    return cmd_suno_ui(args)


def cmd_suno_credits(_: argparse.Namespace) -> int:
    py = REPO / "scripts" / "suno" / "suno_auto_gen_dl.py"
    import subprocess

    return subprocess.call([sys.executable, str(py), "--list-credits"])


def cmd_render_batch(args: argparse.Namespace) -> int:
    cfg = load_trend_config()
    opts = RenderOpts(lyrics="none", use_ai_inspiration=False, review_queue=bool(args.review_queue))
    limit = int(args.limit)
    results = render_batch(
        cfg,
        limit,
        limit=limit,
        opts=opts,
        allow_repeat=bool(args.allow_repeat),
    )
    ok = sum(1 for r in results if r.get("status") in ("ok", "rendered"))
    print(json.dumps({"rendered": ok, "total": len(results), "results": results}, indent=2, ensure_ascii=False))
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Trend Drive MV pipeline (HDD / SV_BACKUP)")
    sub = ap.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="Create HDD folders and seed style briefs")

    sub.add_parser("plan", help="Show briefs, music, and footage status")

    p_gp = sub.add_parser("gen-prompts", help="Write suno_prompts.json from style briefs")
    p_gp.add_argument("--print-suno-cmd", action="store_true", help="Print suggested suno_batch_auto command")

    p_one = sub.add_parser("render-one", help="Render one driving MV")
    p_one.add_argument("--music", type=str, default=None, help="Specific audio file (default: pick unpublished)")
    p_one.add_argument("--review-queue", action="store_true", help="Also package into review queue")
    p_one.add_argument("--allow-repeat", action="store_true", help="Allow re-render of published music")

    p_batch = sub.add_parser("render-batch", help="Render multiple MVs")
    p_batch.add_argument("--limit", type=int, default=1)
    p_batch.add_argument("--review-queue", action="store_true")
    p_batch.add_argument("--allow-repeat", action="store_true")

    p_ext = sub.add_parser("extend-audio", help="Extend Suno MP3s to min_mv_duration (loop/stitch)")
    p_ext.add_argument("--category", default="trend_phonk_highway")
    p_ext.add_argument("--limit", type=int, default=0)

    p_ui = sub.add_parser("suno-ui", help="Suno browser UI batch (recommended for premium)")
    p_ui.add_argument("--category", default=None, help="Only one category e.g. trend_phonk_highway")

    p_suno = sub.add_parser("suno-generate", help="Suno UI batch (default) or --api for API mode")
    p_suno.add_argument("--api", action="store_true", help="Use suno_auto_gen_dl API instead of UI batch")
    p_suno.add_argument("--model", default=None, help="Suno mv model (API mode only)")
    p_suno.add_argument("--category", default=None, help="Only one prompt category")
    p_suno.add_argument("--headless", action="store_true", help="Headless browser (API mode or override)")
    p_suno.add_argument("--list-credits", action="store_true", help="Show credits only (API)")

    sub.add_parser("suno-credits", help="Show Suno subscription credits")

    p_res = sub.add_parser("research", help="YouTube Data API trend research (all music channels)")
    p_res.add_argument("--token", default=None, help="OAuth token (default token_music.json)")

    p_apply = sub.add_parser("research-apply", help="Apply latest research → per-channel style briefs")
    p_apply.add_argument("--min-score", type=float, default=1.0, help="Min niche avg_score to emit brief")
    p_apply.add_argument("--gen-prompts", action="store_true", help="Also write suno_prompts.json")

    p_ai = sub.add_parser("research-ai", help="YouTube AI music niche research (independent)")
    p_ai.add_argument("--token", default=None, help="OAuth token (default token_music.json)")

    p_orch = sub.add_parser(
        "research-orchestrate",
        help="YouTube research → briefs → operate ALL music channels",
    )
    p_orch.add_argument("--token", default=None, help="OAuth token for research refresh")
    p_orch.add_argument(
        "--channels",
        default=None,
        help="Comma-separated channel ids (default: all in routing yaml)",
    )
    p_orch.add_argument("--check-only", action="store_true", help="Readiness only, no research/render")
    p_orch.add_argument("--no-research", action="store_true", help="Reuse latest_research.json")
    p_orch.add_argument("--no-apply", action="store_true", help="Skip research-apply")
    p_orch.add_argument("--no-dispatch", action="store_true", help="Research + briefs only")
    p_orch.add_argument("--skip-render", action="store_true", help="Briefs/hints only")
    p_orch.add_argument("--render-limit", type=int, default=1, help="Max MV renders per channel")
    p_orch.add_argument("--force", action="store_true", help="Render despite SAFE_MODE")

    p_month = sub.add_parser(
        "monthly-produce",
        help="YouTube research + monthly Suno catalogs (10k credits) + MV render",
    )
    p_month.add_argument("--no-research", action="store_true", help="Skip YouTube refresh")
    p_month.add_argument("--execute-suno", action="store_true", help="Run Suno UI batches (suno_batch_auto)")
    p_month.add_argument("--skip-render", action="store_true", help="Catalogs only, no MV render")
    p_month.add_argument("--seed", type=int, default=None)

    sub.add_parser("suno-budget", help="Show monthly Suno credit plan vs spent")

    p_cat = sub.add_parser("gen-catalog", help="Generate fully differentiated song catalog and titles")
    p_cat.add_argument("--brief", default="phonk_highway", help="Style brief id")
    p_cat.add_argument("--count", type=int, default=12)
    p_cat.add_argument("--seed", type=int, default=20260818)
    p_cat.add_argument(
        "--continue-existing",
        action="store_true",
        help="Append to existing category instead of independent _diff folder",
    )

    p_sc = sub.add_parser("suno-catalog", help="Suno UI batch from differentiated catalog only")
    p_sc.add_argument("--brief", default="phonk_highway")
    p_sc.add_argument("--count", type=int, default=12)
    p_sc.add_argument("--catalog", default=None, help="Path to catalog JSON")

    ns = ap.parse_args(argv)
    handlers = {
        "init": cmd_init,
        "plan": cmd_plan,
        "gen-prompts": cmd_gen_prompts,
        "render-one": cmd_render_one,
        "render-batch": cmd_render_batch,
        "suno-generate": cmd_suno_generate,
        "suno-ui": cmd_suno_ui,
        "suno-credits": cmd_suno_credits,
        "extend-audio": cmd_extend_audio,
        "research": cmd_research,
        "research-ai": cmd_research_ai,
        "research-apply": cmd_research_apply,
        "research-orchestrate": cmd_research_orchestrate,
        "monthly-produce": cmd_monthly_produce,
        "suno-budget": cmd_suno_budget,
        "gen-catalog": cmd_gen_catalog,
        "suno-catalog": cmd_suno_catalog,
    }
    return handlers[ns.command](ns)


if __name__ == "__main__":
    raise SystemExit(main())
