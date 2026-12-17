#!/usr/bin/env python3
"""Deep Sleep video pipeline — static night footage + felt-piano sleep loop + dark cover.

Independent sleep-channel product line (NOT the public-domain Cover line).

Inputs:
  - A near-static dark visual (e.g. fixed-cam Manhattan Midtown night). Looped to
    the target duration.
  - Deep-sleep audio: either a prebuilt loop (``--audio``) or a folder of Suno
    sleep clips (``--audio-dir``) that get crossfade-stitched + looped here.

Pipeline:
  1. Build / resolve the sleep audio loop to ``--target-hours`` (crossfade stitch
     then stream_loop, quiet loudnorm so it never spikes — sleep-safe).
  2. Loop the video to the same duration, scale to ``--height`` (default 1080 to
     keep multi-hour files sane), burn a low-key opening title (first N seconds).
  3. Export a dark thumbnail with big duration + DEEP SLEEP text.

Output goes to ``--output-dir`` (default /Volumes/SV_CACHE/sleep_deliverables).

Sleep-safe audio rules baked in: target loudness ~-20 LUFS, hard TP limit, no
abrupt mux of original track (original audio is dropped entirely).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

FFMPEG = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
FFPROBE = os.environ.get("FFPROBE_BIN") or shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"

DEFAULT_OUTPUT_DIR = Path("/Volumes/SV_CACHE/sleep_deliverables")
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".aac"}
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


def list_audio(audio_dir: Path) -> list[Path]:
    out: list[Path] = []
    for p in sorted(audio_dir.rglob("*")):
        if p.is_file() and not p.name.startswith("._") and p.suffix.lower() in AUDIO_EXTS \
                and p.stat().st_size > 65536:
            out.append(p)
    return out


def stitch_crossfade(clips: list[Path], work_dir: Path, *, crossfade: float,
                     timeout: float) -> Path | None:
    """Crossfade-stitch clips into one seam-free base track."""
    work_dir.mkdir(parents=True, exist_ok=True)
    acc = work_dir / "acc.m4a"
    shutil.copy2(clips[0], acc) if clips[0].suffix.lower() == ".m4a" else None
    if not acc.is_file():
        rc, _ = _run([FFMPEG, "-y", "-i", str(clips[0]), "-c:a", "aac", "-b:a", "256k",
                      str(acc)], timeout=timeout)
        if rc != 0:
            return None
    for i in range(1, len(clips)):
        nxt = work_dir / "next.m4a"
        rc, tail = _run(
            [FFMPEG, "-y", "-i", str(acc), "-i", str(clips[i]),
             "-filter_complex", f"[0][1]acrossfade=d={crossfade}:c1=tri:c2=tri",
             "-c:a", "aac", "-b:a", "256k", str(nxt)],
            timeout=timeout,
        )
        if rc != 0 or not nxt.is_file():
            return None
        nxt.replace(acc)
    return acc


def build_sleep_audio(audio: Path | None, audio_dir: Path | None, target_sec: float,
                      work_dir: Path, *, crossfade: float, lufs: float,
                      timeout: float) -> tuple[Path | None, dict]:
    meta: dict = {}
    work_dir.mkdir(parents=True, exist_ok=True)
    if audio and audio.is_file():
        base = audio
        meta["audio_source"] = "prebuilt"
    elif audio_dir and audio_dir.is_dir():
        clips = list_audio(audio_dir)
        meta["audio_source"] = "stitched"
        meta["clip_count"] = len(clips)
        if not clips:
            return None, {**meta, "error": "no_audio_clips"}
        base = stitch_crossfade(clips, work_dir, crossfade=crossfade, timeout=timeout)
        if base is None:
            return None, {**meta, "error": "stitch_failed"}
    else:
        return None, {"error": "no_audio_input"}

    loop = work_dir / "sleep_loop.m4a"
    rc, tail = _run(
        [FFMPEG, "-y", "-stream_loop", "-1", "-i", str(base), "-t", f"{target_sec:.3f}",
         "-af", f"loudnorm=I={lufs:.1f}:TP=-2.0:LRA=7",
         "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2", str(loop)],
        timeout=timeout,
    )
    if rc != 0 or not loop.is_file():
        return None, {**meta, "error": "loop_failed", "stderr_tail": tail[-1500:]}
    meta["loop"] = str(loop)
    return loop, meta


def _esc(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
            .replace("%", "\\%").replace("[", "\\[").replace("]", "\\]"))


def build_title_vf(title_main: str, title_sub: str, height: int, title_sec: float) -> str:
    fs_main = max(54, int(height * 0.07))
    fs_sub = max(30, int(height * 0.034))
    alpha = (f"if(lt(t,1.5),t/1.5,"
             f"if(lt(t,{title_sec - 1.5:.2f}),1,"
             f"if(lt(t,{title_sec:.2f}),({title_sec:.2f}-t)/1.5,0)))")
    enable = f"lt(t,{title_sec:.2f})"
    font = FONT_BOLD if Path(FONT_BOLD).is_file() else FONT_REG
    parts = [
        f"drawtext=fontfile='{font}':text='{_esc(title_main)}':fontsize={fs_main}:"
        f"fontcolor=white@0.92:borderw=0:shadowcolor=black@0.7:shadowx=2:shadowy=2:"
        f"x=(w-text_w)/2:y=(h-text_h)/2-{int(fs_sub*0.9)}:alpha='{alpha}':enable='{enable}'",
    ]
    if title_sub.strip():
        parts.append(
            f"drawtext=fontfile='{font}':text='{_esc(title_sub)}':fontsize={fs_sub}:"
            f"fontcolor=white@0.8:borderw=0:shadowcolor=black@0.7:shadowx=2:shadowy=2:"
            f"x=(w-text_w)/2:y=(h-text_h)/2+{int(fs_main*0.7)}:alpha='{alpha}':enable='{enable}'"
        )
    return ",".join(parts)


def render(video: Path, audio_loop: Path, out: Path, *, target_sec: float, height: int,
           title_main: str, title_sub: str, title_sec: float, bitrate: str,
           dim: float, timeout: float) -> tuple[bool, dict]:
    title_vf = build_title_vf(title_main, title_sub, height, title_sec)
    # Slightly dim the footage so it is sleep-friendly (ev ~ -dim stops via curves).
    vf = (f"scale=-2:{height},format=yuv420p,"
          f"eq=brightness={-abs(dim):.3f}:saturation=0.92,"
          f"{title_vf}")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / f"{out.stem}._tmp_{os.getpid()}.mp4"
    report: dict = {
        "video": str(video), "audio_loop": str(audio_loop), "output": str(out),
        "target_sec": target_sec, "height": height, "title_main": title_main,
        "title_sub": title_sub,
    }
    enc_attempts = [
        ["-c:v", "h264_videotoolbox", "-b:v", bitrate, "-profile:v", "high", "-tag:v", "avc1"],
        ["-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p"],
    ]
    last = ""
    for enc in enc_attempts:
        cmd = [
            FFMPEG, "-hide_banner", "-nostdin", "-y",
            "-stream_loop", "-1", "-i", str(video),
            "-i", str(audio_loop),
            "-t", f"{target_sec:.3f}",
            "-vf", vf,
            "-map", "0:v:0", "-map", "1:a:0",
            *enc,
            "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2",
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


def export_thumbnail(video: Path, out_jpg: Path, *, title_main: str, hours_label: str,
                     at_sec: float, timeout: float) -> bool:
    font = FONT_BOLD if Path(FONT_BOLD).is_file() else FONT_REG
    vf = (
        "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,"
        "eq=brightness=-0.06:saturation=0.9,"
        "drawbox=x=0:y=0:w=iw:h=ih:color=black@0.35:t=fill,"
        f"drawtext=fontfile='{font}':text='DEEP SLEEP':fontsize=64:fontcolor=white@0.9:"
        f"borderw=0:shadowcolor=black@0.7:shadowx=2:shadowy=2:x=(w-text_w)/2:y=(h-text_h)/2-120,"
        f"drawtext=fontfile='{font}':text='{_esc(title_main)}':fontsize=46:fontcolor=white@0.82:"
        f"borderw=0:shadowcolor=black@0.7:shadowx=2:shadowy=2:x=(w-text_w)/2:y=(h-text_h)/2-30,"
        f"drawtext=fontfile='{font}':text='{_esc(hours_label)}':fontsize=110:fontcolor=white:"
        f"borderw=0:shadowcolor=black@0.8:shadowx=3:shadowy=3:x=(w-text_w)/2:y=(h-text_h)/2+70"
    )
    rc, _ = _run([FFMPEG, "-hide_banner", "-y", "-ss", f"{at_sec:.1f}", "-i", str(video),
                  "-frames:v", "1", "-vf", vf, "-q:v", "2", str(out_jpg)], timeout=timeout)
    return rc == 0 and out_jpg.is_file()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", type=Path, required=True, help="Near-static dark night footage.")
    ap.add_argument("--audio", type=Path, default=None, help="Prebuilt sleep loop audio.")
    ap.add_argument("--audio-dir", type=Path, default=None, help="Folder of Suno sleep clips.")
    ap.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    ap.add_argument("--slug", default="deep_sleep")
    ap.add_argument("--target-hours", type=float, default=3.0)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--title-main", default="Deep Sleep Piano")
    ap.add_argument("--title-sub", default="Manhattan Midnight")
    ap.add_argument("--hours-label", default="", help="Thumbnail big text (default: Nh -> '3 HOURS').")
    ap.add_argument("--title-sec", type=float, default=10.0)
    ap.add_argument("--crossfade", type=float, default=4.0)
    ap.add_argument("--lufs", type=float, default=-20.0, help="Target loudness (sleep = quiet).")
    ap.add_argument("--bitrate", default="8M")
    ap.add_argument("--dim", type=float, default=0.04, help="Brightness reduction (sleep-friendly).")
    ap.add_argument("--timeout", type=float, default=8 * 3600)
    args = ap.parse_args()

    video = args.video.expanduser().resolve()
    if not video.is_file():
        print(f"ERROR: not a file: {video}", file=sys.stderr)
        return 2
    if not args.audio and not args.audio_dir:
        print("ERROR: provide --audio (prebuilt loop) or --audio-dir (Suno clips).", file=sys.stderr)
        return 2

    out_dir = args.output_dir.expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir = out_dir / f"_work_{video.stem}"
    out_video = out_dir / f"{video.stem}_{args.slug}.mp4"
    out_thumb = out_dir / f"{video.stem}_{args.slug}.jpg"

    target_sec = max(60.0, args.target_hours * 3600.0)
    hours_label = args.hours_label or (f"{int(round(args.target_hours))} HOURS")

    print(f"+ video: {video.name}  target={args.target_hours}h  height={args.height}p")
    print("+ building sleep audio loop ...", flush=True)
    loop, ameta = build_sleep_audio(args.audio, args.audio_dir, target_sec, work_dir,
                                    crossfade=args.crossfade, lufs=args.lufs,
                                    timeout=min(args.timeout, 4 * 3600))
    if loop is None:
        print(f"ERROR: sleep audio: {json.dumps(ameta, ensure_ascii=False)}", file=sys.stderr)
        return 1
    print(f"  audio loop ok ({ameta.get('audio_source')}) -> {loop.name}", flush=True)

    print("+ exporting thumbnail ...", flush=True)
    thumb_ok = export_thumbnail(video, out_thumb, title_main=args.title_main,
                                hours_label=hours_label, at_sec=min(20.0, probe_duration(video) / 2),
                                timeout=600)
    print(f"  thumbnail: {'ok' if thumb_ok else 'FAILED'} -> {out_thumb.name}", flush=True)

    print("+ rendering full sleep video (long step) ...", flush=True)
    ok, report = render(video, loop, out_video, target_sec=target_sec, height=args.height,
                        title_main=args.title_main, title_sub=args.title_sub,
                        title_sec=args.title_sec, bitrate=args.bitrate, dim=args.dim,
                        timeout=args.timeout)
    report["audio_meta"] = ameta
    report["thumbnail"] = str(out_thumb) if thumb_ok else None
    report["finished_at"] = datetime.now(timezone.utc).isoformat()
    report["ok"] = ok
    rep_path = out_dir / f"{video.stem}_{args.slug}_report.json"
    rep_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    if ok:
        print(f"OK: {out_video}")
        print(f"REPORT: {rep_path}")
        return 0
    print(json.dumps(report, indent=2, ensure_ascii=False), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
