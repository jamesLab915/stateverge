"""Render layer: twinkle overlay, thumbnails, and the 2h MV assembler.

Visual recipe per variant:
  * 70% real ferry/harbor footage + 30% AI holiday-style images (Ken-Burns)
  * twinkle / flicker sparkle overlay (screen blend)
  * concatenated/looped Suno songs as audio bed (loudnorm + fades)

Production assembly renders each timeline segment to a normalized intermediate,
concat-demuxes them, applies twinkle in one pass, then muxes audio. Use
``sample_sec`` to render a short proof clip without finished songs.
"""
from __future__ import annotations

import json
import os
import random
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FFMPEG = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = os.environ.get("FFPROBE_BIN") or shutil.which("ffprobe") or "ffprobe"

VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv", ".webm"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
AUDIO_EXTS = {".mp3", ".m4a", ".wav", ".flac", ".aac"}

_TINTS = {
    "white": (1.0, 1.0, 1.0),
    "warm": (1.0, 0.86, 0.6),
    "gold": (1.0, 0.82, 0.45),
    "cool": (0.7, 0.85, 1.0),
}


def probe_duration(path: Path) -> float:
    try:
        r = subprocess.run(
            [FFPROBE, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=120, check=False,
        )
        return max(0.0, float((r.stdout or "0").strip().splitlines()[0]))
    except (ValueError, IndexError, subprocess.TimeoutExpired):
        return 0.0


def _run(cmd: list[str], *, timeout: float) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return int(r.returncode or 0), ((r.stderr or "") + (r.stdout or ""))[-8000:]
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    except OSError as exc:
        return 125, repr(exc)


def venc_args(encoder: str, fps: int, *, bitrate: str = "12M", crf: int = 20,
              preset: str = "veryfast") -> list[str]:
    """Video-encode args for either VideoToolbox (HW) or libx264 (SW)."""
    if encoder == "h264_videotoolbox":
        return ["-c:v", "h264_videotoolbox", "-b:v", bitrate, "-r", str(fps),
                "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-r", str(fps),
            "-pix_fmt", "yuv420p"]


def list_media(root: Path, exts: set[str]) -> list[Path]:
    if not root.is_dir():
        return []
    return sorted(
        p for p in root.iterdir()
        if p.is_file() and p.suffix.lower() in exts and not p.name.startswith("._")
    )


# --- twinkle -----------------------------------------------------------------

def twinkle_source(w: int, h: int, fps: int, dur: float, opts: dict[str, Any]) -> tuple[str, str]:
    """Return (filtergraph_source, out_label) generating a sparkle layer.

    The layer is a small random-threshold field (cheap) scaled up + tinted,
    meant to be screen-blended over the base video.
    """
    density = int(opts.get("density", 130))
    intensity = float(opts.get("intensity", 0.85))
    size = float(opts.get("size", 1.7))
    color = str(opts.get("color", "white")).lower()
    rr, gg, bb = _TINTS.get(color, _TINTS["white"])
    lw = 480
    lh = max(2, round(lw * h / max(1, w)))
    p = max(0.90, 1.0 - density / float(lw * lh))
    lvl = max(1, min(255, int(255 * intensity)))
    cm = (
        f"colorchannelmixer="
        f"{rr}:0:0:0:0:{gg}:0:0:0:0:{bb}:0:0:0:0:1"
    )
    # variable-brightness sparkles + soft glow -> reads as twinkling lights
    src = (
        f"color=c=black:s={lw}x{lh}:r={fps}:d={dur:.3f},"
        f"format=gray8,"
        f"geq=lum='if(gt(random(1)\\,{p:.6f})\\,{lvl}\\,0)',"
        f"gblur=sigma={size:.2f},"
        f"scale={w}:{h}:flags=bilinear,"
        f"eq=contrast=1.4:brightness=0.02,"
        f"format=gbrp,{cm}[tw]"
    )
    return src, "tw"


def apply_twinkle(in_video: Path, out_video: Path, *, w: int, h: int, fps: int,
                  opts: dict[str, Any], blend: str = "screen",
                  encoder: str = "libx264", bitrate: str = "12M",
                  timeout: float = 6 * 3600) -> dict:
    dur = probe_duration(in_video)
    src, lbl = twinkle_source(w, h, fps, dur, opts)
    fc = (
        f"[0:v]format=gbrp[base];"
        f"{src};"
        f"[base][{lbl}]blend=all_mode={blend},format=yuv420p[outv]"
    )
    cmd = [
        FFMPEG, "-hide_banner", "-nostdin", "-y",
        "-i", str(in_video),
        "-filter_complex", fc,
        "-map", "[outv]",
        *venc_args(encoder, fps, bitrate=bitrate, crf=19, preset="medium"),
        str(out_video),
    ]
    rc, tail = _run(cmd, timeout=timeout)
    return {"ok": rc == 0 and out_video.is_file(), "returncode": rc, "stderr_tail": tail[-2000:]}


# --- thumbnail ---------------------------------------------------------------

def _esc_drawtext(text: str) -> str:
    return text.replace("\\", "\\\\").replace("'", "\u2019").replace(":", "\\:").replace("%", "\\%")


def render_thumbnail(*, source: Path, title: str, subtitle: str, out: Path,
                     size: str = "1280x720", font: str | None = None,
                     twinkle_opts: dict[str, Any] | None = None) -> dict:
    """1280x720 thumbnail: source image/frame + big title + subtitle (+ optional twinkle)."""
    w, h = (int(x) for x in size.lower().split("x"))
    out.parent.mkdir(parents=True, exist_ok=True)
    fontfile = font or "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
    title_fs = max(56, int(h * 0.13))
    sub_fs = max(30, int(h * 0.055))
    t_esc, s_esc = _esc_drawtext(title), _esc_drawtext(subtitle)
    ff = f":fontfile='{fontfile}'" if Path(fontfile).is_file() else ""
    draw = (
        f"drawtext=text='{t_esc}'{ff}:fontsize={title_fs}:fontcolor=white:"
        f"borderw=5:bordercolor=black@0.85:x=(w-text_w)/2:y=h*0.40-text_h/2,"
        f"drawtext=text='{s_esc}'{ff}:fontsize={sub_fs}:fontcolor=white@0.92:"
        f"borderw=3:bordercolor=black@0.8:x=(w-text_w)/2:y=h*0.62"
    )
    base = (
        f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
        f"eq=brightness=-0.04:saturation=1.06,{draw}"
    )
    is_img = source.suffix.lower() in IMAGE_EXTS
    if twinkle_opts and twinkle_opts.get("enabled", True):
        src, lbl = twinkle_source(w, h, fps=1, dur=1.0, opts=twinkle_opts)
        fc = (
            f"[0:v]{base},format=gbrp[bg];{src};"
            f"[bg][{lbl}]blend=all_mode=screen,format=yuv420p[outv]"
        )
        cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error"]
        cmd += (["-loop", "1", "-i", str(source)] if is_img else ["-ss", "0.5", "-i", str(source)])
        cmd += ["-filter_complex", fc, "-map", "[outv]", "-frames:v", "1", "-q:v", "2", str(out)]
    else:
        cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error"]
        cmd += (["-i", str(source)] if is_img else ["-ss", "0.5", "-i", str(source)])
        cmd += ["-vf", base, "-frames:v", "1", "-q:v", "2", str(out)]
    rc, tail = _run(cmd, timeout=180)
    return {"ok": rc == 0 and out.is_file(), "returncode": rc, "out": str(out), "stderr_tail": tail[-1500:]}


# --- timeline + assembly -----------------------------------------------------

@dataclass
class Segment:
    kind: str  # "ferry" | "image"
    path: str
    dur: float
    start: float = 0.0


def build_timeline(*, ferry: list[Path], images: list[Path], target_sec: float,
                   ferry_ratio: float, image_seg_sec: float, seed: int = 7,
                   max_ferry_seg_sec: float = 40.0) -> list[Segment]:
    """Interleave ferry footage (~70%) and image segments (~30%) up to target_sec.

    Ratio-driven: at each step we add whichever kind keeps the running image
    share near ``1 - ferry_ratio``. Ferry clips are sliced to
    ``max_ferry_seg_sec`` so the mix stays accurate even with very long clips.
    Clips/images loop as needed to fill the target.
    """
    rng = random.Random(seed)
    ferry_pool = list(ferry or [])
    image_pool = list(images or [])
    rng.shuffle(ferry_pool)
    rng.shuffle(image_pool)
    image_ratio = max(0.0, 1.0 - ferry_ratio)
    dur_cache: dict[str, float] = {}
    segs: list[Segment] = []
    total = 0.0
    fi = ii = 0
    ferry_used = image_used = 0.0
    misses = 0
    while total < target_sec and (ferry_pool or image_pool):
        remaining = target_sec - total
        cur_img_share = image_used / total if total > 0 else 0.0
        want_image = bool(image_pool) and (cur_img_share < image_ratio or not ferry_pool)
        if want_image:
            img = image_pool[ii % len(image_pool)]
            ii += 1
            d = min(image_seg_sec, remaining)
            segs.append(Segment("image", str(img), round(d, 2)))
            image_used += d
        else:
            clip = ferry_pool[fi % len(ferry_pool)]
            fi += 1
            cd = dur_cache.get(str(clip))
            if cd is None:
                cd = probe_duration(clip)
                dur_cache[str(clip)] = cd
            if cd <= 0:
                misses += 1
                if misses > len(ferry_pool) + 4:
                    break
                continue
            seg_len = min(cd, max_ferry_seg_sec, remaining)
            if seg_len <= 0.5:
                continue
            start = round(rng.uniform(0, max(0.0, cd - seg_len)), 2) if cd > seg_len else 0.0
            segs.append(Segment("ferry", str(clip), round(seg_len, 2), start=start))
            ferry_used += seg_len
        total = ferry_used + image_used
    return segs


def timeline_summary(segs: list[Segment]) -> dict[str, Any]:
    f = sum(s.dur for s in segs if s.kind == "ferry")
    i = sum(s.dur for s in segs if s.kind == "image")
    tot = f + i
    return {
        "segments": len(segs),
        "ferry_segments": sum(1 for s in segs if s.kind == "ferry"),
        "image_segments": sum(1 for s in segs if s.kind == "image"),
        "ferry_sec": round(f, 1),
        "image_sec": round(i, 1),
        "total_sec": round(tot, 1),
        "ferry_pct": round(100 * f / tot, 1) if tot else 0,
        "image_pct": round(100 * i / tot, 1) if tot else 0,
    }


def _render_segment(seg: Segment, idx: int, work: Path, *, w: int, h: int, fps: int,
                    ken_burns: bool, encoder: str, bitrate: str, hwaccel: str,
                    twinkle_opts: dict[str, Any] | None, blend: str, timeout: float) -> Path | None:
    out = work / f"seg_{idx:04d}.mp4"
    common_v = [*venc_args(encoder, fps, bitrate=bitrate), "-an"]
    if seg.kind == "image":
        if ken_burns:
            frames = max(1, int(seg.dur * fps))
            uw, uh = int(w * 1.2), int(h * 1.2)
            base = (
                f"scale={uw}:{uh}:force_original_aspect_ratio=increase,crop={uw}:{uh},"
                f"zoompan=z='min(zoom+0.0008,1.12)':d={frames}:s={w}x{h}:fps={fps}:"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)',setsar=1"
            )
        else:
            base = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps={fps}"
        in_args = ["-loop", "1", "-t", f"{seg.dur:.3f}", "-i", seg.path]
    else:
        base = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps={fps}"
        seek = ["-ss", f"{seg.start:.3f}"] if seg.start > 0 else []
        hw = ["-hwaccel", hwaccel] if hwaccel else []
        in_args = [*hw, *seek, "-t", f"{seg.dur:.3f}", "-i", seg.path]

    use_tw = bool(twinkle_opts and twinkle_opts.get("enabled", True))
    if use_tw and not (twinkle_opts.get("on_images_only") and seg.kind != "image"):
        src, lbl = twinkle_source(w, h, fps, seg.dur, twinkle_opts)
        fc = f"[0:v]{base},format=gbrp[b];{src};[b][{lbl}]blend=all_mode={blend},format=yuv420p[outv]"
        cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *in_args,
               "-filter_complex", fc, "-map", "[outv]", *common_v, str(out)]
    else:
        cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *in_args,
               "-vf", base, *common_v, str(out)]
    rc, _ = _run(cmd, timeout=timeout)
    return out if (rc == 0 and out.is_file() and out.stat().st_size > 2048) else None


def assemble_visual(segs: list[Segment], out_video: Path, work: Path, *,
                    w: int, h: int, fps: int, ken_burns: bool,
                    encoder: str = "libx264", bitrate: str = "12M", hwaccel: str = "",
                    twinkle_opts: dict[str, Any] | None = None, blend: str = "screen",
                    seg_timeout: float = 1800, concat_timeout: float = 8 * 3600) -> dict:
    work.mkdir(parents=True, exist_ok=True)
    rendered: list[Path] = []
    for idx, seg in enumerate(segs):
        r = _render_segment(seg, idx, work, w=w, h=h, fps=fps, ken_burns=ken_burns,
                            encoder=encoder, bitrate=bitrate, hwaccel=hwaccel,
                            twinkle_opts=twinkle_opts, blend=blend, timeout=seg_timeout)
        if r:
            rendered.append(r)
    if not rendered:
        return {"ok": False, "error": "no_segments_rendered"}
    listfile = work / "concat.txt"
    listfile.write_text("".join(f"file '{p.as_posix()}'\n" for p in rendered), encoding="utf-8")
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
           "-i", str(listfile), "-c", "copy", str(out_video)]
    rc, tail = _run(cmd, timeout=concat_timeout)
    if rc != 0 or not out_video.is_file():
        cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
               "-i", str(listfile), *venc_args(encoder, fps, bitrate=bitrate), str(out_video)]
        rc, tail = _run(cmd, timeout=concat_timeout)
    return {"ok": rc == 0 and out_video.is_file(), "returncode": rc,
            "segments_rendered": len(rendered), "stderr_tail": tail[-2000:]}


def build_audio_bed(songs: list[Path], out_audio: Path, *, target_sec: float,
                    loudnorm: str = "I=-16:TP=-1.5:LRA=11", crossfade_sec: float = 4.0,
                    timeout: float = 3 * 3600) -> dict:
    """Concatenate songs (loop to target), loudnorm, fade in/out."""
    songs = [s for s in songs if s.is_file()]
    if not songs:
        return {"ok": False, "error": "no_songs"}
    inputs: list[str] = []
    for s in songs:
        inputs += ["-i", str(s)]
    n = len(songs)
    fc = "".join(f"[{i}:a]aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}];" for i in range(n))
    fc += "".join(f"[a{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1[cat];"
    fade_out_start = max(0.0, target_sec - 6.0)
    fc += (
        f"[cat]aloop=loop=-1:size=2e9,atrim=duration={target_sec:.3f},asetpts=PTS-STARTPTS,"
        f"afade=t=in:st=0:d=3,afade=t=out:st={fade_out_start:.3f}:d=6,"
        f"loudnorm={loudnorm}[aout]"
    )
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *inputs,
           "-filter_complex", fc, "-map", "[aout]",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(out_audio)]
    rc, tail = _run(cmd, timeout=timeout)
    return {"ok": rc == 0 and out_audio.is_file(), "returncode": rc, "stderr_tail": tail[-2000:]}


def mux(video: Path, audio: Path | None, out: Path, *, timeout: float = 3 * 3600) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    if audio and audio.is_file():
        cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
               "-i", str(video), "-i", str(audio),
               "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
               "-shortest", "-movflags", "+faststart", str(out)]
    else:
        cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
               "-i", str(video), "-c", "copy", "-movflags", "+faststart", str(out)]
    rc, tail = _run(cmd, timeout=timeout)
    return {"ok": rc == 0 and out.is_file(), "returncode": rc, "stderr_tail": tail[-2000:]}
