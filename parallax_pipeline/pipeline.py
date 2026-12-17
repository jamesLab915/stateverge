"""Main orchestrator: video -> parallax motion art (profile-aware).

Pipeline stages:
    1. extract_frames   FFmpeg: video -> PNG frames
    2. stylize_frames   ComfyUI: frames -> illustration style (per profile)
    3. select_keyframe  pick sharpest stylized frame (Laplacian variance)
    4. depthflow_render DepthFlow: keyframe -> parallax loop
    5. merge_audio      FFmpeg: add original audio -> final_output.mp4

A style profile (--profile) selects the SD model, prompts, and sampler/denoise
parameters. Output/work dirs auto-include the profile name:
    /Volumes/SV_CACHE/parallax_deliverables/{clip_name}_{profile}/

Resume support is built into each stage. Use --force to redo, or --from /
--only to run a subset.

Usage:
    python3 pipeline.py --input clip.mov --profile anime
    python3 pipeline.py --input clip.mov --profile cyberpunk --format landscape
    python3 pipeline.py --input clip.mov --profile concept --from stylize
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time

from config import (
    available_profiles,
    ensure_dirs,
    load_profile,
    model_paths,
    output_resolution,
    resolve_paths,
    validate,
)

STAGES = ["extract", "stylize", "keyframe", "depthflow", "merge"]


def _banner(text: str) -> None:
    line = "=" * 64
    print(f"\n{line}\n  {text}\n{line}")


def run(args: argparse.Namespace) -> int:
    # 1. Load the selected profile (base + profile merged into one cfg dict).
    try:
        cfg = load_profile(args.profile)
    except ValueError as exc:
        print(f"[fatal] {exc}")
        return 1

    if not args.input:
        print("[fatal] --input is required (path to source video).")
        return 1

    # 2. Apply CLI overrides before resolving derived paths.
    if args.format:
        cfg["FORMAT"] = args.format
    if args.fps:
        cfg["FPS"] = args.fps

    resolve_paths(cfg, args.input, work_dir=args.work_dir, output_dir=args.output_dir)
    ensure_dirs(cfg)

    # 3. Determine which stages to run.
    if args.only:
        stages = [args.only]
    else:
        start = STAGES.index(args.from_stage) if args.from_stage else 0
        stages = STAGES[start:]

    ckpt_path, cn_path = model_paths(cfg)

    _banner("Video -> Parallax Motion Art")
    print(f"[parallax] profile: {cfg['PROFILE']} | model: {cfg['SD_MODEL']}")
    print(f"  Input:     {cfg['INPUT_VIDEO']}")
    print(f"  Format:    {cfg['FORMAT']} {output_resolution(cfg)}")
    print(f"  Sampler:   {cfg['SAMPLER']} -> {cfg['SAMPLER_NAME']}/{cfg['SCHEDULER']} "
          f"| steps={cfg['STEPS']} cfg={cfg['CFG_SCALE']} denoise={cfg['DENOISE_STRENGTH']}")
    print(f"  Work dir:  {cfg['WORK_DIR']}")
    print(f"  Output:    {cfg['OUTPUT_DIR']}")
    print(f"  Stages:    {', '.join(stages)}")

    # 4. Startup validation. The SD/ControlNet models and ComfyUI are only
    #    needed for stylization, so validation runs when that stage is included
    #    (keeps resume runs like --only depthflow working without the model).
    if "stylize" in stages:
        errors = validate(cfg, require_comfyui=True)
        if errors:
            print("\n[fatal] startup validation failed:")
            for e in errors:
                print(f"  - {e}")
            return 1

    results: dict[str, str] = {}
    started = time.time()

    if "extract" in stages:
        _banner("1/5  Extract frames")
        import extract_frames
        n = extract_frames.extract_frames(cfg, force=args.force)
        results["frames"] = f"{n} frames"

    if "stylize" in stages:
        _banner("2/5  Stylize frames (ComfyUI)")
        import stylize_frames
        ok, fail = stylize_frames.stylize_frames(cfg, force=args.force)
        results["stylized"] = f"{ok} ok / {fail} failed"
        if ok == 0:
            print("  [error] No frames were stylized; cannot continue.")
            return 3

    if "keyframe" in stages:
        _banner("3/5  Select keyframe")
        import select_keyframe
        chosen = select_keyframe.select_keyframe(cfg)
        results["keyframe"] = chosen

    if "depthflow" in stages:
        _banner("4/5  DepthFlow parallax render")
        import depthflow_render
        try:
            out = depthflow_render.render_parallax(cfg, force=args.force)
            results["parallax"] = out
        except depthflow_render.DepthFlowError as exc:
            print(f"  [error] {exc}")
            return 4

    if "merge" in stages:
        _banner("5/5  Merge audio")
        import merge_audio
        final = merge_audio.merge_audio(cfg, force=args.force)
        results["final"] = final

    elapsed = time.time() - started
    _banner("Pipeline complete")
    print(f"  profile   : {cfg['PROFILE']}")
    for k, v in results.items():
        print(f"  {k:10s}: {v}")
    print(f"  elapsed   : {elapsed:.1f}s")
    if "final" in results:
        print(f"\n  Final video: {results['final']}")
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    profiles = available_profiles() or ["anime", "concept", "cyberpunk"]
    p = argparse.ArgumentParser(
        description="Convert video footage into parallax motion art (local, MPS).",
    )
    p.add_argument("--input", help="Path to source video.")
    p.add_argument(
        "--profile", choices=profiles, default="anime",
        help="Style profile (default: anime).",
    )
    p.add_argument("--output-dir", dest="output_dir", help="Override output dir.")
    p.add_argument("--work-dir", dest="work_dir", help="Override temp working dir.")
    p.add_argument("--format", choices=["shorts", "landscape"], help="Aspect ratio.")
    p.add_argument(
        "--fps", type=float,
        help="Frame extraction/sampling FPS (fractional ok, e.g. 0.1 = 1 frame/10s).",
    )
    p.add_argument("--force", action="store_true", help="Redo stages, ignore cache.")
    p.add_argument(
        "--from", dest="from_stage", choices=STAGES,
        help="Start from this stage (resume).",
    )
    p.add_argument("--only", choices=STAGES, help="Run only this single stage.")
    return p.parse_args(argv)


def main() -> int:
    args = parse_args(sys.argv[1:])
    try:
        return run(args)
    except KeyboardInterrupt:
        print("\n[interrupted]")
        return 130
    except Exception as exc:  # noqa: BLE001
        print(f"\n[fatal] {type(exc).__name__}: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
