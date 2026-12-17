#!/usr/bin/env python3
"""Batch audio cleanup for a folder of MOV/MP4 (iPhone-safe CFR via audio_cleanup_pipeline)."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

PIPELINE = Path(__file__).resolve().parent / "audio_cleanup_pipeline.py"
EXTS = {".mov", ".mp4", ".m4v", ".mkv"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input_dir", type=Path, help="Folder of source videos")
    ap.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Default: <input_dir>_denoised or <input_dir>_wind_clean with --wind",
    )
    ap.add_argument(
        "--preset",
        choices=("general", "wind"),
        default="general",
        help="general=HP+afftdn; wind=rumble/hiss EQ for outdoor wind (default: general)",
    )
    ap.add_argument("--skip-existing", action="store_true", default=True)
    ap.add_argument("--no-skip-existing", dest="skip_existing", action="store_false")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    inp_dir = args.input_dir.expanduser().resolve()
    if not inp_dir.is_dir():
        print(f"not a directory: {inp_dir}", file=sys.stderr)
        return 2

    wind = args.preset == "wind"
    suffix = "_wind_clean" if wind else "_denoised"
    default_out = inp_dir.parent / f"{inp_dir.name}_wind_clean" if wind else inp_dir.parent / f"{inp_dir.name}_denoised"
    out_dir = args.output_dir.expanduser().resolve() if args.output_dir else default_out
    out_dir.mkdir(parents=True, exist_ok=True)

    files = sorted(
        p for p in inp_dir.iterdir()
        if p.is_file() and p.suffix.lower() in EXTS
    )
    if not files:
        print(f"no videos in {inp_dir}", file=sys.stderr)
        return 2

    files.sort(key=lambda p: p.stat().st_size)

    log_path = out_dir / "batch_denoise_log.jsonl"
    summary: dict[str, object] = {
        "input_dir": str(inp_dir),
        "output_dir": str(out_dir),
        "preset": args.preset,
        "total": len(files),
        "ok": 0,
        "skipped": 0,
        "failed": 0,
        "items": [],
    }

    for i, src in enumerate(files, 1):
        out_name = f"{src.stem}{suffix}.mp4"
        dst = out_dir / out_name
        if args.skip_existing and dst.is_file() and dst.stat().st_size > 4096:
            print(f"[{i}/{len(files)}] skip existing {dst.name}")
            summary["skipped"] = int(summary["skipped"]) + 1
            summary["items"].append({"input": str(src), "output": str(dst), "status": "skipped"})
            continue

        print(f"[{i}/{len(files)}] {src.name} -> {dst.name} ({args.preset})")
        if args.dry_run:
            summary["items"].append({"input": str(src), "output": str(dst), "status": "dry_run"})
            continue

        t0 = time.perf_counter()
        cmd = [
            sys.executable,
            str(PIPELINE),
            "--input",
            str(src),
            "--output-dir",
            str(out_dir),
            "--output-name",
            out_name,
        ]
        if wind:
            cmd.append("--wind")
        if args.verbose:
            cmd.append("-v")
        r = subprocess.run(cmd, capture_output=not args.verbose, text=True)
        elapsed = round(time.perf_counter() - t0, 1)
        ok = r.returncode == 0 and dst.is_file() and dst.stat().st_size > 4096
        status = "ok" if ok else "failed"
        if ok:
            summary["ok"] = int(summary["ok"]) + 1
        else:
            summary["failed"] = int(summary["failed"]) + 1
        item = {
            "input": str(src),
            "output": str(dst),
            "status": status,
            "seconds": elapsed,
            "returncode": r.returncode,
            "preset": args.preset,
        }
        if not args.verbose and r.stderr:
            item["stderr_tail"] = (r.stderr or "")[-2000:]
        summary["items"].append(item)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    summary_path = out_dir / "batch_denoise_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if int(summary["failed"]) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
