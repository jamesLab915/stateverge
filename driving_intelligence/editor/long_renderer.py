"""Long-form renderer. READ-ONLY source. Stream-copy when possible + optional music mix."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from driving_intelligence.config import assert_derived_output, cache_root, load_config


def _ffmpeg() -> str:
    return shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"


def pick_music(cfg: dict[str, Any], style: str) -> Path | None:
    root = Path(str(cfg.get("music_root") or "/Volumes/SV_CACHE/04_AUDIO/music"))
    if not root.is_dir():
        return None
    prefer = []
    sl = style.lower()
    if "rain" in sl:
        prefer += ["rain", "sleep_rain"]
    if "night" in sl:
        prefer += ["night", "ambient", "cinematic"]
    prefer += ["ambient", "cinematic", "piano"]
    cands: list[Path] = []
    for p in root.rglob("*"):
        if p.suffix.lower() in {".mp3", ".m4a", ".wav"} and p.is_file():
            cands.append(p)
    if not cands:
        return None
    for token in prefer:
        for p in cands:
            if token in p.name.lower() or token in str(p).lower():
                return p
    return cands[0]


def render_long(
    *,
    source: Path,
    shots: list[dict[str, Any]],
    dest: Path,
    cfg: dict[str, Any] | None = None,
    music: Path | None = None,
    original_gain: float = 0.04,
) -> dict[str, Any]:
    cfg = cfg or load_config()
    dest.parent.mkdir(parents=True, exist_ok=True)
    assert_derived_output(source, dest)
    if not shots:
        return {"ok": False, "error": "NO_SHOTS"}
    ffmpeg = _ffmpeg()
    work = cache_root(cfg) / "render_parts" / dest.stem
    work.mkdir(parents=True, exist_ok=True)

    # Fast path: one continuous keep from ~start → copy range then mix audio
    if len(shots) == 1:
        a = float(shots[0]["start_time"])
        dur = max(0.2, float(shots[0]["end_time"]) - a)
        cut = work / "single.mp4"
        assert_derived_output(source, cut)
        r = subprocess.run(
            [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{a:.3f}", "-i", str(source), "-t", f"{dur:.3f}",
                "-c", "copy", "-avoid_negative_ts", "make_zero", str(cut),
            ],
            capture_output=True, text=True, timeout=1800,
        )
        concat_out = cut if r.returncode == 0 and cut.is_file() and cut.stat().st_size > 1000 else None
        if concat_out is None:
            r = subprocess.run(
                [
                    ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{a:.3f}", "-i", str(source), "-t", f"{dur:.3f}",
                    "-c:v", "h264_videotoolbox", "-b:v", "10M",
                    "-vf", "scale=1920:-2", "-r", "30",
                    "-c:a", "aac", "-b:a", "192k", str(cut),
                ],
                capture_output=True, text=True, timeout=7200,
            )
            concat_out = cut if r.returncode == 0 and cut.is_file() else None
        if concat_out is None:
            return {"ok": False, "error": "SINGLE_SHOT_FAILED"}
        return _mix_or_copy(concat_out, dest, source, cfg, music, original_gain, n_parts=1)

    parts: list[Path] = []
    for i, sh in enumerate(shots):
        a = float(sh["start_time"])
        dur = max(0.2, float(sh["end_time"]) - a)
        part = work / f"part_{i:03d}.mp4"
        assert_derived_output(source, part)
        cmd = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{a:.3f}", "-i", str(source),
            "-t", f"{dur:.3f}",
            "-c", "copy", "-avoid_negative_ts", "make_zero",
            str(part),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if r.returncode != 0 or not part.is_file() or part.stat().st_size < 1000:
            # fallback re-encode this part (VideoToolbox)
            cmd = [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-ss", f"{a:.3f}", "-i", str(source),
                "-t", f"{dur:.3f}",
                "-c:v", "h264_videotoolbox", "-b:v", "12M",
                "-c:a", "aac", "-b:a", "192k",
                str(part),
            ]
            r2 = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
            if r2.returncode != 0 or not part.is_file():
                continue
        parts.append(part)
    if not parts:
        return {"ok": False, "error": "NO_PARTS"}

    concat_list = work / "concat.txt"
    concat_list.write_text("".join(f"file '{p}'\n" for p in parts), encoding="utf-8")
    concat_out = work / "concat.mp4"
    assert_derived_output(source, concat_out)
    r = subprocess.run(
        [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-c", "copy", str(concat_out),
        ],
        capture_output=True, text=True, timeout=1800,
    )
    if r.returncode != 0 or not concat_out.is_file():
        return {"ok": False, "error": "CONCAT_FAILED", "stderr": (r.stderr or "")[-800]}

    return _mix_or_copy(concat_out, dest, source, cfg, music, original_gain, n_parts=len(parts))


def _has_audio(path: Path) -> bool:
    ffprobe = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"
    try:
        r = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=30,
        )
        return bool((r.stdout or "").strip())
    except Exception:
        return False


def _mix_or_copy(
    concat_out: Path,
    dest: Path,
    source: Path,
    cfg: dict[str, Any],
    music: Path | None,
    original_gain: float,
    n_parts: int,
) -> dict[str, Any]:
    music = music or (pick_music(cfg, str(cfg.get("music_style_default") or "night_drive")) if cfg.get("music_enabled", True) else None)
    ffmpeg = _ffmpeg()
    if music and music.is_file() and cfg.get("music_enabled", True):
        has_a = _has_audio(concat_out)
        if has_a:
            filt = f"[0:a]volume={original_gain}[a0];[1:a]volume=0.55[a1];[a0][a1]amix=inputs=2:duration=first:dropout_transition=2[a]"
        else:
            filt = "[1:a]volume=0.7[a]"
        cmd = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(concat_out),
            "-stream_loop", "-1", "-i", str(music),
            "-filter_complex", filt,
            "-map", "0:v", "-map", "[a]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
            str(dest),
        ]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        if r.returncode != 0:
            shutil.copy2(concat_out, dest)
            return {
                "ok": True, "path": str(dest), "music": None,
                "fallback": "music_mix_failed", "n_parts": n_parts,
                "stderr": (r.stderr or "")[-400],
            }
        return {"ok": True, "path": str(dest), "music": str(music), "n_parts": n_parts, "original_gain": original_gain}
    shutil.copy2(concat_out, dest)
    return {"ok": True, "path": str(dest), "music": None, "n_parts": n_parts}
