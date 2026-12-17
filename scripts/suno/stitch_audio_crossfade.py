#!/usr/bin/env python3
"""Crossfade-stitch many audio clips into ONE seamless track in a single ffmpeg pass.

Avoids the O(n) re-encode problem of sequential acrossfade (make_sleep_loop.sh):
all clips are inputs to one filter_complex acrossfade chain → single encode.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

FFMPEG = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = os.environ.get("FFPROBE_BIN") or shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".aac"}


def probe_duration(path: Path) -> float:
    r = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=False)
    try:
        return float((r.stdout or "0").strip().splitlines()[0])
    except (ValueError, IndexError):
        return 0.0


def list_audio(audio_dir: Path) -> list[Path]:
    out: list[Path] = []
    for p in sorted(audio_dir.rglob("*")):
        if p.is_file() and not p.name.startswith("._") and p.suffix.lower() in AUDIO_EXTS \
                and p.stat().st_size > 65536:
            out.append(p)
    return out


def build_filter(n: int, crossfade: float, lufs: float | None) -> str:
    # Normalize every input to a common format first, then chain acrossfade.
    parts = []
    for i in range(n):
        parts.append(f"[{i}:a]aformat=sample_fmts=fltp:channel_layouts=stereo:sample_rates=48000[a{i}]")
    if n == 1:
        chain = "[a0]anull[mix]"
    else:
        prev = "a0"
        for i in range(1, n):
            out = "mix" if i == n - 1 else f"x{i}"
            parts.append(f"[{prev}][a{i}]acrossfade=d={crossfade}:c1=tri:c2=tri[{out}]")
            prev = out
        chain = ";".join([])  # already appended
    fc = ";".join(parts)
    if lufs is not None:
        fc += f";[mix]loudnorm=I={lufs:.1f}:TP=-2.0:LRA=7[out]"
        return fc
    fc += ";[mix]anull[out]"
    return fc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--audio-dir", type=Path, default=None)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--crossfade", type=float, default=4.0)
    ap.add_argument("--lufs", type=float, default=-20.0, help="Target loudness; pass -999 to skip.")
    ap.add_argument("--timeout", type=float, default=3 * 3600)
    args = ap.parse_args()

    if not args.audio_dir or not args.audio_dir.is_dir():
        print("ERROR: --audio-dir required", file=sys.stderr)
        return 2
    clips = list_audio(args.audio_dir)
    if not clips:
        print("ERROR: no audio clips found", file=sys.stderr)
        return 2

    lufs = None if args.lufs <= -900 else args.lufs
    fc = build_filter(len(clips), args.crossfade, lufs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [FFMPEG, "-hide_banner", "-nostdin", "-y"]
    for c in clips:
        cmd += ["-i", str(c)]
    cmd += ["-filter_complex", fc, "-map", "[out]",
            "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2", str(args.out)]

    print(f"+ stitching {len(clips)} clips (crossfade={args.crossfade}s) -> {args.out.name}", flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout, check=False)
    if r.returncode != 0 or not args.out.is_file():
        print((r.stderr or "")[-3000:], file=sys.stderr)
        return 1
    dur = probe_duration(args.out)
    print(f"OK: {args.out}")
    print(f"DURATION_SEC={dur:.3f}")
    print(f"DURATION_HOURS={dur/3600:.5f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
