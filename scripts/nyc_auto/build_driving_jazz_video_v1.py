#!/usr/bin/env python3
"""Driving video → 10% original audio + jazz bed + opening title cover burn + thumbnail.

One reusable pass for NYC long-form driving videos. Mirrors the prior
``_work_3190`` flow (shuffled jazz concat bed) but as a single committed tool.

Steps:
  1. Build a shuffled jazz concat bed (loops to cover full source duration).
  2. Single ffmpeg pass: original audio at ``--orig-volume`` (default 0.10) mixed
     with the jazz bed, opening title card burned into the first ``--title-sec``
     seconds (fade in/out), video re-encoded with h264_videotoolbox.
  3. Export a 1280x720 thumbnail JPG with the same title.

Output goes to ``--output-dir`` (default /Volumes/SV_CACHE/driving_deliverables),
never the raw source dir.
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

DEFAULT_JAZZ_DIR = Path("/Volumes/SV_BACKUP/suno/stateverge_public_domain_classic/jazz")
DEFAULT_OUTPUT_DIR = Path("/Volumes/SV_CACHE/driving_deliverables")
FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_REG = "/System/Library/Fonts/Supplemental/Arial.ttf"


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
        [FFPROBE, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        timeout=120,
    )
    try:
        return max(0.0, float(out.strip().splitlines()[0]))
    except (ValueError, IndexError):
        return 0.0


def list_jazz(jazz_dir: Path) -> list[Path]:
    out: list[Path] = []
    for p in sorted(jazz_dir.glob("jazz_*.mp3")):
        if p.is_file() and not p.name.startswith("._") and p.stat().st_size > 65536:
            out.append(p)
    return out


def build_jazz_bed(jazz_dir: Path, target_dur: float, work_dir: Path, rng: random.Random,
                   *, timeout: float) -> tuple[Path | None, list[Path], str]:
    tracks = list_jazz(jazz_dir)
    if not tracks:
        return None, [], "no_jazz_tracks"
    work_dir.mkdir(parents=True, exist_ok=True)

    # Shuffle and accumulate enough tracks (by duration) to cover the target.
    pool = tracks[:]
    rng.shuffle(pool)
    chosen: list[Path] = []
    total = 0.0
    i = 0
    while total < target_dur + 30:
        track = pool[i % len(pool)]
        chosen.append(track)
        total += probe_duration(track)
        i += 1
        if i > 2000:
            break

    lst = work_dir / "jazz_list.txt"
    lst.write_text("\n".join(f"file '{p}'" for p in chosen) + "\n", encoding="utf-8")
    bed = work_dir / "jazz_bgm.m4a"
    cmd = [
        FFMPEG, "-hide_banner", "-nostdin", "-y",
        "-f", "concat", "-safe", "0", "-i", str(lst),
        "-t", f"{target_dur:.3f}",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        str(bed),
    ]
    rc, tail = _run(cmd, timeout=timeout)
    if rc != 0 or not bed.is_file() or bed.stat().st_size < 4096:
        return None, chosen, tail[-2000:]
    return bed, chosen, "ok"


def _esc(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
            .replace("%", "\\%").replace("[", "\\[").replace("]", "\\]"))


def build_title_vf(title_main: str, title_sub: str, height: int, title_sec: float) -> str:
    fs_main = max(72, int(height * 0.085))
    fs_sub = max(40, int(height * 0.042))
    fade = title_sec
    alpha = (
        f"if(lt(t,1),t,"
        f"if(lt(t,{fade - 1:.2f}),1,"
        f"if(lt(t,{fade:.2f}),{fade:.2f}-t,0)))"
    )
    enable = f"lt(t,{fade:.2f})"
    font_main = FONT_BOLD if Path(FONT_BOLD).is_file() else FONT_REG
    parts = [
        f"drawtext=fontfile='{font_main}':text='{_esc(title_main)}':"
        f"fontsize={fs_main}:fontcolor=white:borderw=5:bordercolor=black@0.85:"
        f"shadowcolor=black@0.6:shadowx=2:shadowy=2:"
        f"x=(w-text_w)/2:y=(h-text_h)/2-{int(fs_sub*0.9)}:"
        f"alpha='{alpha}':enable='{enable}'",
    ]
    if title_sub.strip():
        parts.append(
            f"drawtext=fontfile='{font_main}':text='{_esc(title_sub)}':"
            f"fontsize={fs_sub}:fontcolor=white@0.95:borderw=4:bordercolor=black@0.85:"
            f"shadowcolor=black@0.6:shadowx=2:shadowy=2:"
            f"x=(w-text_w)/2:y=(h-text_h)/2+{int(fs_main*0.8)}:"
            f"alpha='{alpha}':enable='{enable}'"
        )
    return ",".join(parts)


def render(input_video: Path, bed: Path, out: Path, *, title_main: str, title_sub: str,
           orig_volume: float, title_sec: float, height: int, bitrate: str,
           timeout: float) -> tuple[bool, dict]:
    dur = probe_duration(input_video)
    vf = build_title_vf(title_main, title_sub, height, title_sec)
    ov = max(0.0, min(1.0, orig_volume))
    fade_out_start = max(0.0, dur - 3.0)
    fc = (
        f"[0:v]{vf}[vout];"
        f"[0:a:0]aformat=sample_fmts=fltp:channel_layouts=stereo,volume={ov:.4f}[bed];"
        f"[1:a]aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"atrim=duration={dur:.3f},asetpts=PTS-STARTPTS,"
        f"afade=t=in:st=0:d=2,afade=t=out:st={fade_out_start:.3f}:d=3[mus];"
        f"[bed][mus]amix=inputs=2:duration=first:dropout_transition=2:normalize=0,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / f"{out.stem}._tmp_{os.getpid()}.mp4"
    report: dict = {
        "input": str(input_video), "output": str(out), "jazz_bed": str(bed),
        "duration_sec": dur, "orig_volume": ov, "title_main": title_main,
        "title_sub": title_sub, "title_sec": title_sec,
    }
    enc_attempts = [
        ["-c:v", "h264_videotoolbox", "-b:v", bitrate, "-profile:v", "high", "-tag:v", "avc1"],
        ["-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p"],
    ]
    last = ""
    for enc in enc_attempts:
        cmd = [
            FFMPEG, "-hide_banner", "-nostdin", "-y",
            "-i", str(input_video), "-i", str(bed),
            "-filter_complex", fc,
            "-map", "[vout]", "-map", "[aout]",
            *enc,
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart",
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


def export_thumbnail(input_video: Path, out_jpg: Path, *, title_main: str, title_sub: str,
                     at_sec: float, timeout: float) -> bool:
    fs_main = 96
    fs_sub = 52
    font_main = FONT_BOLD if Path(FONT_BOLD).is_file() else FONT_REG
    vf = (
        "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
        "drawbox=x=0:y=0:w=iw:h=ih:color=black@0.25:t=fill,"
        f"drawtext=fontfile='{font_main}':text='{_esc(title_main)}':fontsize={fs_main}:"
        f"fontcolor=white:borderw=5:bordercolor=black@0.85:x=(w-text_w)/2:y=(h-text_h)/2-50,"
        f"drawtext=fontfile='{font_main}':text='{_esc(title_sub)}':fontsize={fs_sub}:"
        f"fontcolor=white@0.95:borderw=4:bordercolor=black@0.85:x=(w-text_w)/2:y=(h-text_h)/2+70"
    )
    cmd = [
        FFMPEG, "-hide_banner", "-y", "-ss", f"{at_sec:.1f}", "-i", str(input_video),
        "-frames:v", "1", "-vf", vf, "-q:v", "2", str(out_jpg),
    ]
    rc, _ = _run(cmd, timeout=timeout)
    return rc == 0 and out_jpg.is_file()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    ap.add_argument("--slug", default="soho_harlem_jazz")
    ap.add_argument("--jazz-dir", type=Path, default=DEFAULT_JAZZ_DIR)
    ap.add_argument("--title-main", default="SoHo to Harlem")
    ap.add_argument("--title-sub", default="1 Hour NYC Driving Tour")
    ap.add_argument("--orig-volume", type=float, default=0.10)
    ap.add_argument("--title-sec", type=float, default=9.0)
    ap.add_argument("--bitrate", default="40M")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--timeout", type=float, default=6 * 3600)
    args = ap.parse_args()

    inp = args.input.expanduser().resolve()
    if not inp.is_file():
        print(f"ERROR: not a file: {inp}", file=sys.stderr)
        return 2

    rng = random.Random(args.seed if args.seed is not None else datetime.now().timestamp())
    out_dir = args.output_dir.expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir = out_dir / f"_work_{inp.stem}"
    out_video = out_dir / f"{inp.stem}_{args.slug}.mp4"
    out_thumb = out_dir / f"{inp.stem}_{args.slug}.jpg"

    dur = probe_duration(inp)
    rc, htail = _run([FFPROBE, "-v", "error", "-select_streams", "v:0",
                      "-show_entries", "stream=height", "-of", "csv=p=0", str(inp)], timeout=60)
    try:
        height = int((htail.strip().splitlines() or ["2160"])[0])
    except (ValueError, IndexError):
        height = 2160

    print(f"+ source: {inp.name}  dur={dur:.1f}s  height={height}")
    print("+ building jazz bed ...", flush=True)
    bed, chosen, bed_msg = build_jazz_bed(args.jazz_dir, dur, work_dir, rng,
                                          timeout=min(args.timeout, 3600))
    if bed is None:
        print(f"ERROR: jazz bed failed: {bed_msg}", file=sys.stderr)
        return 1
    print(f"  jazz bed ok: {len(chosen)} tracks -> {bed.name}", flush=True)

    print("+ exporting thumbnail ...", flush=True)
    thumb_ok = export_thumbnail(inp, out_thumb, title_main=args.title_main,
                                title_sub=args.title_sub, at_sec=min(30.0, dur / 2),
                                timeout=600)
    print(f"  thumbnail: {'ok' if thumb_ok else 'FAILED'} -> {out_thumb.name}", flush=True)

    print("+ rendering full video (this is the long step) ...", flush=True)
    ok, report = render(inp, bed, out_video, title_main=args.title_main,
                        title_sub=args.title_sub, orig_volume=args.orig_volume,
                        title_sec=args.title_sec, height=height, bitrate=args.bitrate,
                        timeout=args.timeout)
    report["thumbnail"] = str(out_thumb) if thumb_ok else None
    report["jazz_tracks"] = [p.name for p in chosen]
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["ok"] = ok
    rep_path = out_dir / f"{inp.stem}_{args.slug}_report.json"
    rep_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    if ok:
        print(f"OK: {out_video}")
        print(f"REPORT: {rep_path}")
        return 0
    print(json.dumps(report, indent=2, ensure_ascii=False), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
