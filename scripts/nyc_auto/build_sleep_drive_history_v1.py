#!/usr/bin/env python3
"""Driving clip → trim head, drop original audio, sleep-piano bed, route title + history cards.

Output defaults to /Volumes/SV_CACHE/driving_deliverables (never overwrites raw source).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

FFMPEG = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = os.environ.get("FFPROBE_BIN") or shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
DEFAULT_MUSIC_DIR = Path("/Volumes/SV_BACKUP/suno/stateverge_vocal_v2/en_supp_sleep")
DEFAULT_OUTPUT_DIR = Path("/Volumes/SV_CACHE/driving_deliverables")
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_REG = "/System/Library/Fonts/Supplemental/Arial.ttf"
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".aac"}


def _run(cmd: list[str], *, timeout: float) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    except OSError as exc:
        return 125, repr(exc)
    return int(r.returncode or 0), ((r.stderr or "") + (r.stdout or ""))[-12000:]


def probe_duration(path: Path) -> float:
    rc, out = _run(
        [
            FFPROBE,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        timeout=120,
    )
    try:
        return max(0.0, float(out.strip().splitlines()[0]))
    except (ValueError, IndexError):
        return 0.0


def _esc(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("'", "\\'")
        .replace("%", "\\%")
        .replace("[", "\\[")
        .replace("]", "\\]")
    )


def list_tracks(music_dir: Path) -> list[Path]:
    out: list[Path] = []
    for p in sorted(music_dir.glob("*")):
        if not p.is_file() or p.name.startswith("._"):
            continue
        if p.suffix.lower() in AUDIO_EXTS and p.stat().st_size > 65536:
            out.append(p)
    return out


def build_music_bed(
    tracks: list[Path],
    target_dur: float,
    work_dir: Path,
    rng: random.Random,
    *,
    crossfade: float,
    lufs: float,
    timeout: float,
) -> tuple[Path | None, dict]:
    meta: dict = {"track_count": len(tracks)}
    if not tracks:
        return None, {**meta, "error": "no_tracks"}

    work_dir.mkdir(parents=True, exist_ok=True)
    pool = tracks[:]
    rng.shuffle(pool)
    chosen: list[Path] = []
    total = 0.0
    idx = 0
    while total < target_dur + 30 and idx < len(pool) * 3:
        p = pool[idx % len(pool)]
        chosen.append(p)
        total += probe_duration(p)
        idx += 1

    concat_list = work_dir / "music_concat.txt"
    lines = [f"file '{p}'" for p in chosen]
    concat_list.write_text("\n".join(lines) + "\n", encoding="utf-8")
    stitched = work_dir / "music_stitched.m4a"
    rc, tail = _run(
        [
            FFMPEG,
            "-hide_banner",
            "-nostdin",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-vn",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            str(stitched),
        ],
        timeout=timeout,
    )
    if rc != 0 or not stitched.is_file():
        return None, {**meta, "error": "concat_failed", "stderr": tail[-1500:]}

    loop = work_dir / "music_loop.m4a"
    rc, tail = _run(
        [
            FFMPEG,
            "-hide_banner",
            "-nostdin",
            "-y",
            "-stream_loop",
            "-1",
            "-i",
            str(stitched),
            "-t",
            f"{target_dur:.3f}",
            "-vn",
            "-af",
            f"afade=t=in:st=0:d=3,afade=t=out:st={max(0.0, target_dur - 4):.3f}:d=4,"
            f"loudnorm=I={lufs:.1f}:TP=-2.0:LRA=7",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(loop),
        ],
        timeout=timeout,
    )
    if rc != 0 or not loop.is_file():
        return None, {**meta, "error": "loop_failed", "stderr": tail[-1500:]}
    meta["bed"] = str(loop)
    meta["chosen_tracks"] = [str(p) for p in chosen]
    return loop, meta


def _alpha_fade(t0: float, t1: float) -> str:
    fade = min(1.5, (t1 - t0) / 4)
    return (
        f"if(lt(t,{t0:.2f}),0,"
        f"if(lt(t,{t0 + fade:.2f}),(t-{t0:.2f})/{fade:.2f},"
        f"if(lt(t,{t1 - fade:.2f}),1,"
        f"if(lt(t,{t1:.2f}),({t1:.2f}-t)/{fade:.2f},0))))"
    )


def build_history_vf(height: int, cards: list[dict]) -> str:
    font = FONT_BOLD if Path(FONT_BOLD).is_file() else FONT_REG
    fs_title = max(44, int(height * 0.052))
    fs_body = max(28, int(height * 0.028))
    parts = [
        f"scale=-2:{height},fps=30,format=yuv420p",
        "eq=brightness=-0.035:saturation=0.90",
    ]

    # Opening route title (first ~12s)
    t0, t1 = 0.0, 12.0
    alpha = _alpha_fade(t0, t1)
    enable = f"between(t,{t0:.2f},{t1:.2f})"
    parts.append(
        f"drawbox=x=(iw*0.08):y=(ih*0.38):w=(iw*0.84):h=(ih*0.22):color=black@0.55:t=fill:enable='{enable}'"
    )
    parts.append(
        f"drawtext=fontfile='{font}':text='{_esc('SoHo → Holland Tunnel → New Jersey')}':"
        f"fontsize={fs_title}:fontcolor=white@0.95:shadowcolor=black@0.7:shadowx=2:shadowy=2:"
        f"x=(w-text_w)/2:y=h*0.42:alpha='{alpha}':enable='{enable}'"
    )
    parts.append(
        f"drawtext=fontfile='{font}':text='{_esc('Sleep Piano · StateVerge')}':"
        f"fontsize={fs_body}:fontcolor=white@0.82:shadowcolor=black@0.6:shadowx=1:shadowy=1:"
        f"x=(w-text_w)/2:y=h*0.52:alpha='{alpha}':enable='{enable}'"
    )

    for card in cards:
        t0 = float(card["start"])
        t1 = float(card["end"])
        alpha = _alpha_fade(t0, t1)
        enable = f"between(t,{t0:.2f},{t1:.2f})"
        lines = card.get("lines") or []
        box_h = int(height * (0.08 + 0.045 * len(lines)))
        y_box = int(height * 0.72)
        parts.append(
            f"drawbox=x=(iw*0.06):y={y_box}:w=(iw*0.88):h={box_h}:color=black@0.50:t=fill:enable='{enable}'"
        )
        for i, line in enumerate(lines[:3]):
            y = y_box + int(box_h * 0.22) + i * int(fs_body * 1.35)
            parts.append(
                f"drawtext=fontfile='{font}':text='{_esc(line[:120])}':"
                f"fontsize={fs_body}:fontcolor=white@0.92:shadowcolor=black@0.65:shadowx=1:shadowy=1:"
                f"x=(w*0.08):y={y}:alpha='{alpha}':enable='{enable}'"
            )
    return ",".join(parts)


DEFAULT_HISTORY = [
    {
        "start": 45,
        "end": 58,
        "lines": [
            "Holland Tunnel · Opened November 13, 1927",
            "The first vehicular tunnel under the Hudson River",
        ],
    },
    {
        "start": 140,
        "end": 155,
        "lines": [
            "Named for chief engineer Clifford Holland",
            "Twin tubes · about 1.6 miles (2.6 km) · Canal St to Jersey City",
        ],
    },
    {
        "start": 250,
        "end": 265,
        "lines": [
            "From SoHo and Lower Manhattan into New Jersey",
            "A direct link between NYC and the Garden State since 1927",
        ],
    },
    {
        "start": 360,
        "end": 375,
        "lines": [
            "1920s engineers pioneered large-scale tunnel ventilation",
            "Four massive fan buildings still mark the Hudson skyline",
        ],
    },
    {
        "start": 470,
        "end": 485,
        "lines": [
            "Nearly a century of daily crossings",
            "Still one of the busiest Hudson River routes today",
        ],
    },
    {
        "start": 580,
        "end": 595,
        "lines": [
            "Holland Tunnel · Historic Engineering Landmark",
            "Filmed June 6, 2026 · StateVerge Sleep Drive",
        ],
    },
]


def render(
    input_video: Path,
    music_bed: Path,
    out: Path,
    *,
    trim_start: float,
    target_dur: float,
    height: int,
    history_cards: list[dict],
    bitrate: str,
    timeout: float,
) -> tuple[bool, dict]:
    vf = build_history_vf(height, history_cards)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / f"{out.stem}._tmp_{os.getpid()}.mp4"
    report: dict = {
        "input": str(input_video),
        "output": str(out),
        "trim_start_sec": trim_start,
        "target_dur_sec": target_dur,
        "music_bed": str(music_bed),
    }
    enc_attempts = [
        ["-c:v", "h264_videotoolbox", "-b:v", bitrate, "-profile:v", "high", "-tag:v", "avc1"],
        ["-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p"],
    ]
    last = ""
    for enc in enc_attempts:
        cmd = [
            FFMPEG,
            "-hide_banner",
            "-nostdin",
            "-y",
            "-ss",
            f"{trim_start:.3f}",
            "-i",
            str(input_video),
            "-i",
            str(music_bed),
            "-t",
            f"{target_dur:.3f}",
            "-vf",
            vf,
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            *enc,
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            str(tmp),
        ]
        rc, tail = _run(cmd, timeout=timeout)
        last = tail
        if rc == 0 and tmp.is_file() and tmp.stat().st_size > 4096:
            tmp.replace(out)
            report["encoder"] = enc[1]
            return True, report
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
    report["error"] = "encode_failed"
    report["stderr_tail"] = last[-3000:]
    return False, report


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--output", type=Path, default=None)
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    ap.add_argument("--trim-start", type=float, default=120.0, help="Skip first N seconds")
    ap.add_argument("--music-dir", type=Path, default=DEFAULT_MUSIC_DIR)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--bitrate", default="12M")
    ap.add_argument("--lufs", type=float, default=-20.0, help="Sleep-safe loudness target")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--encode-timeout-sec", type=float, default=7200)
    args = ap.parse_args()

    src = args.input.resolve()
    if not src.is_file():
        print(f"Missing input: {src}", file=sys.stderr)
        return 1

    full_dur = probe_duration(src)
    target_dur = max(1.0, full_dur - args.trim_start)
    stem = src.stem
    out_dir = args.output_dir / f"{stem}_sleep_history"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = args.output or (out_dir / f"{stem}_sleep_holland_tunnel.mp4")
    work = out_dir / "_work"
    work.mkdir(parents=True, exist_ok=True)

    tracks = list_tracks(args.music_dir)
    rng = random.Random(args.seed)
    bed, bed_meta = build_music_bed(
        tracks,
        target_dur,
        work,
        rng,
        crossfade=4.0,
        lufs=args.lufs,
        timeout=args.encode_timeout_sec,
    )
    if bed is None:
        print(json.dumps(bed_meta, indent=2), file=sys.stderr)
        return 2

    cards = DEFAULT_HISTORY[:]
    # Drop cards that start after clip ends
    cards = [c for c in cards if float(c["start"]) < target_dur - 5]

    ok, rep = render(
        src,
        bed,
        out,
        trim_start=args.trim_start,
        target_dur=target_dur,
        height=args.height,
        history_cards=cards,
        bitrate=args.bitrate,
        timeout=args.encode_timeout_sec,
    )
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": str(src),
        "full_duration_sec": full_dur,
        "output_duration_sec": target_dur,
        "trim_start_sec": args.trim_start,
        "music": bed_meta,
        "render": rep,
        "history_cards": cards,
        "ok": ok,
    }
    (out_dir / "build_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"OK={ok}")
    print(f"OUTPUT={out}")
    print(f"REPORT={out_dir / 'build_report.json'}")
    return 0 if ok else 3


if __name__ == "__main__":
    raise SystemExit(main())
