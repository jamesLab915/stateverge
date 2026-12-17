#!/usr/bin/env python3
"""Export YouTube thumbnail for Holland Tunnel sleep drive deliverable."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_REG = "/System/Library/Fonts/Supplemental/Arial.ttf"


def _esc(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("%", "\\%")
    )


def export_thumb(
    video: Path,
    out_jpg: Path,
    *,
    at_sec: float,
    line1: str,
    line2: str,
    line3: str,
) -> bool:
    font = FONT_BOLD if Path(FONT_BOLD).is_file() else FONT_REG
    vf = (
        "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
        "eq=brightness=-0.06:saturation=0.95,"
        "drawbox=x=0:y=0:w=iw:h=ih:color=black@0.35:t=fill,"
        "drawbox=x=(iw*0.06):y=(ih*0.58):w=(iw*0.88):h=(ih*0.34):color=black@0.55:t=fill,"
        f"drawtext=fontfile='{font}':text='{_esc(line1)}':fontsize=58:"
        f"fontcolor=white:borderw=4:bordercolor=black@0.85:x=(w-text_w)/2:y=h*0.60,"
        f"drawtext=fontfile='{font}':text='{_esc(line2)}':fontsize=40:"
        f"fontcolor=white@0.95:borderw=3:bordercolor=black@0.8:x=(w-text_w)/2:y=h*0.72,"
        f"drawtext=fontfile='{font}':text='{_esc(line3)}':fontsize=30:"
        f"fontcolor=0xFFD966:borderw=2:bordercolor=black@0.75:x=(w-text_w)/2:y=h*0.82"
    )
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG,
        "-hide_banner",
        "-y",
        "-ss",
        f"{at_sec:.1f}",
        "-i",
        str(video),
        "-frames:v",
        "1",
        "-vf",
        vf,
        "-q:v",
        "2",
        str(out_jpg),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
    return r.returncode == 0 and out_jpg.is_file()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--at-sec", type=float, default=75.0)
    args = ap.parse_args()
    ok = export_thumb(
        args.video,
        args.output,
        at_sec=args.at_sec,
        line1="MANHATTAN  →  NEW JERSEY",
        line2="Holland Tunnel · Cross-Hudson Drive",
        line3="Sleep Piano · Historic 1927 Tunnel",
    )
    print(f"OK={ok} OUTPUT={args.output}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
