#!/usr/bin/env python3
"""Footage + all-jazz (shuffled, one pass) -> video looped to audio length.

Flow (different from build_driving_jazz_video_v1):
  1. Take ALL jazz tracks, shuffle randomly, concat ONE pass (each track once).
     This shuffled mix is the full soundtrack (original footage audio dropped).
  2. Loop the video to match the jazz mix duration (audio drives length).
  3. Optional opening title burn (off by default), optional thumbnail.

Output goes to --output-dir (a deliverables dir), never the raw source dir.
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
DEFAULT_OUTPUT_DIR = Path("/Volumes/SV_CACHE/deep_focus_deliverables")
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


def build_jazz_mix(jazz_dir: Path, work_dir: Path, rng: random.Random,
                   *, timeout: float) -> tuple[Path | None, list[Path], float, str]:
    """All tracks, shuffled, concatenated ONCE (each track exactly one time)."""
    tracks = list_jazz(jazz_dir)
    if not tracks:
        return None, [], 0.0, "no_jazz_tracks"
    work_dir.mkdir(parents=True, exist_ok=True)
    chosen = tracks[:]
    rng.shuffle(chosen)

    lst = work_dir / "jazz_list.txt"
    lst.write_text("\n".join(f"file '{p}'" for p in chosen) + "\n", encoding="utf-8")
    mix = work_dir / "jazz_mix.m4a"
    cmd = [
        FFMPEG, "-hide_banner", "-nostdin", "-y",
        "-f", "concat", "-safe", "0", "-i", str(lst),
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        str(mix),
    ]
    rc, tail = _run(cmd, timeout=timeout)
    if rc != 0 or not mix.is_file() or mix.stat().st_size < 4096:
        return None, chosen, 0.0, tail[-2000:]
    return mix, chosen, probe_duration(mix), "ok"


def _esc(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
            .replace("%", "\\%").replace("[", "\\[").replace("]", "\\]"))


def build_title_vf(title_main: str, title_sub: str, height: int, title_sec: float) -> str:
    fs_main = max(72, int(height * 0.085))
    fs_sub = max(40, int(height * 0.042))
    fade = title_sec
    alpha = (f"if(lt(t,1),t,if(lt(t,{fade - 1:.2f}),1,"
             f"if(lt(t,{fade:.2f}),{fade:.2f}-t,0)))")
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


def render(input_video: Path, mix: Path, out: Path, *, audio_dur: float, fps: int,
           bitrate: str, height: int, title_main: str, title_sub: str, title_sec: float,
           timeout: float) -> tuple[bool, dict]:
    vchain = [f"fps={fps}"]
    if title_main.strip():
        vchain.append(build_title_vf(title_main, title_sub, height, title_sec))
    fc = f"[0:v]{','.join(vchain)}[vout]"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / f"{out.stem}._tmp_{os.getpid()}.mp4"
    report: dict = {
        "input": str(input_video), "output": str(out), "jazz_mix": str(mix),
        "audio_dur_sec": audio_dur, "fps": fps, "bitrate": bitrate,
        "title_main": title_main, "title_sub": title_sub,
    }
    enc_attempts = [
        ["-c:v", "h264_videotoolbox", "-b:v", bitrate, "-profile:v", "high", "-tag:v", "avc1"],
        ["-c:v", "libx264", "-preset", "fast", "-crf", "21", "-pix_fmt", "yuv420p"],
    ]
    last = ""
    for enc in enc_attempts:
        cmd = [
            FFMPEG, "-hide_banner", "-nostdin", "-y",
            "-stream_loop", "-1", "-i", str(input_video),
            "-i", str(mix),
            "-t", f"{audio_dur:.3f}",
            "-filter_complex", fc,
            "-map", "[vout]", "-map", "1:a",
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
    if not title_main.strip():
        cmd = [FFMPEG, "-hide_banner", "-y", "-ss", f"{at_sec:.1f}", "-i", str(input_video),
               "-frames:v", "1",
               "-vf", "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720",
               "-q:v", "2", str(out_jpg)]
        rc, _ = _run(cmd, timeout=timeout)
        return rc == 0 and out_jpg.is_file()
    fs_main, fs_sub = 96, 52
    font_main = FONT_BOLD if Path(FONT_BOLD).is_file() else FONT_REG
    vf = (
        "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
        "drawbox=x=0:y=0:w=iw:h=ih:color=black@0.25:t=fill,"
        f"drawtext=fontfile='{font_main}':text='{_esc(title_main)}':fontsize={fs_main}:"
        f"fontcolor=white:borderw=5:bordercolor=black@0.85:x=(w-text_w)/2:y=(h-text_h)/2-50,"
        f"drawtext=fontfile='{font_main}':text='{_esc(title_sub)}':fontsize={fs_sub}:"
        f"fontcolor=white@0.95:borderw=4:bordercolor=black@0.85:x=(w-text_w)/2:y=(h-text_h)/2+70"
    )
    cmd = [FFMPEG, "-hide_banner", "-y", "-ss", f"{at_sec:.1f}", "-i", str(input_video),
           "-frames:v", "1", "-vf", vf, "-q:v", "2", str(out_jpg)]
    rc, _ = _run(cmd, timeout=timeout)
    return rc == 0 and out_jpg.is_file()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    ap.add_argument("--slug", default="jazz_focus")
    ap.add_argument("--jazz-dir", type=Path, default=DEFAULT_JAZZ_DIR)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--bitrate", default="20M")
    ap.add_argument("--title-main", default="")
    ap.add_argument("--title-sub", default="")
    ap.add_argument("--title-sec", type=float, default=9.0)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--timeout", type=float, default=8 * 3600)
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

    rc, htail = _run([FFPROBE, "-v", "error", "-select_streams", "v:0",
                      "-show_entries", "stream=height", "-of", "csv=p=0", str(inp)], timeout=60)
    try:
        height = int((htail.strip().splitlines() or ["2160"])[0])
    except (ValueError, IndexError):
        height = 2160

    print(f"+ source: {inp.name}  height={height}", flush=True)
    print("+ building shuffled jazz mix (all tracks, one pass) ...", flush=True)
    mix, chosen, audio_dur, msg = build_jazz_mix(args.jazz_dir, work_dir, rng,
                                                 timeout=min(args.timeout, 3600))
    if mix is None:
        print(f"ERROR: jazz mix failed: {msg}", file=sys.stderr)
        return 1
    print(f"  jazz mix ok: {len(chosen)} tracks -> {audio_dur:.1f}s "
          f"({audio_dur/60:.1f} min)", flush=True)

    print("+ exporting thumbnail ...", flush=True)
    thumb_ok = export_thumbnail(inp, out_thumb, title_main=args.title_main,
                                title_sub=args.title_sub, at_sec=30.0, timeout=600)
    print(f"  thumbnail: {'ok' if thumb_ok else 'FAILED'}", flush=True)

    print(f"+ rendering video looped to {audio_dur/60:.1f} min (long step) ...", flush=True)
    ok, report = render(inp, mix, out_video, audio_dur=audio_dur, fps=args.fps,
                        bitrate=args.bitrate, height=height, title_main=args.title_main,
                        title_sub=args.title_sub, title_sec=args.title_sec,
                        timeout=args.timeout)
    report["thumbnail"] = str(out_thumb) if thumb_ok else None
    report["jazz_tracks_order"] = [p.name for p in chosen]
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
