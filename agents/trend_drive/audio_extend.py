"""Extend short Suno instrumentals to MV-friendly duration (loop / stitch)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = shutil.which("ffprobe") or "ffprobe"


def probe_duration(path: Path) -> float:
    r = subprocess.run(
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
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        return max(0.0, float((r.stdout or "0").strip().splitlines()[0]))
    except (ValueError, IndexError):
        return 0.0


def _loop_audio(src: Path, target_sec: float, out: Path, *, fade_sec: float = 3.0) -> Path:
    """Loop a single track to target duration with gentle in/out fades."""
    out.parent.mkdir(parents=True, exist_ok=True)
    fade = min(fade_sec, max(0.5, target_sec / 20))
    tail = max(0.0, target_sec - fade)
    fc = (
        f"[0:a]aformat=sample_fmts=fltp:channel_layouts=stereo,"
        f"aloop=loop=-1:size=2e+09,atrim=duration={target_sec:.3f},asetpts=PTS-STARTPTS,"
        f"afade=t=in:st=0:d={fade:.2f},afade=t=out:st={tail:.2f}:d={fade:.2f}[a]"
    )
    cmd = [
        FFMPEG,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-filter_complex",
        fc,
        "-map",
        "[a]",
        "-c:a",
        "libmp3lame",
        "-q:a",
        "2",
        str(out),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "audio loop failed")[-500:])
    return out


def _stitch_category(src: Path, target_sec: float, out: Path, *, crossfade: float = 4.0) -> Path:
    """Stitch sibling tracks in the same category folder, then loop if still short."""
    folder = src.parent
    siblings = sorted(
        p
        for p in folder.glob("*.mp3")
        if p.is_file() and not p.name.startswith("._") and probe_duration(p) >= 20.0
    )
    if len(siblings) < 2:
        return _loop_audio(src, target_sec, out)

    # Build crossfade chain across up to 4 tracks
    picks = [src] + [p for p in siblings if p.resolve() != src.resolve()][:3]
    work = out.parent
    segments: list[Path] = []
    total = 0.0
    for p in picks:
        d = probe_duration(p)
        segments.append(p)
        total += max(0.0, d - crossfade)
        if total >= target_sec:
            break

    if len(segments) == 1:
        return _loop_audio(src, target_sec, out)

    # Simple concat demuxer (crossfade via acrossfade in filter is heavier; loop after concat)
    list_file = work / "stitch_list.txt"
    lines = [f"file '{p.resolve().as_posix()}'" for p in segments]
    list_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    stitched = work / "stitched_raw.mp3"
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_file),
            "-c:a",
            "libmp3lame",
            "-q:a",
            "2",
            str(stitched),
        ],
        check=True,
    )
    if probe_duration(stitched) >= target_sec - 2:
        shutil.copy2(stitched, out)
        return out
    return _loop_audio(stitched, target_sec, out)


def prepare_mv_audio(
    music: Path,
    cfg: dict,
    *,
    work_dir: Path | None = None,
) -> tuple[Path, dict]:
    """
    Return (audio_path, meta). Extends short Suno clips to min_mv_duration_sec.
    Skips extend when shorts_mode or track already long enough.
    """
    music = music.expanduser().resolve()
    dur = probe_duration(music)
    min_sec = float(cfg.get("min_mv_duration_sec") or 0)
    max_sec = float(cfg.get("max_mv_duration_sec") or 0)
    shorts_max = float(cfg.get("shorts_max_duration_sec") or 0)
    mode = str(cfg.get("audio_extend_mode") or "loop").strip().lower()

    meta = {
        "source_audio": str(music),
        "source_duration_sec": round(dur, 2),
        "extended": False,
        "extend_mode": mode,
    }

    if min_sec <= 0 or dur >= min_sec - 1:
        meta["final_duration_sec"] = round(dur, 2)
        return music, meta

    if shorts_max > 0 and dur <= shorts_max:
        meta["final_duration_sec"] = round(dur, 2)
        meta["skipped_extend"] = "shorts_length_ok"
        return music, meta

    target = min_sec
    if max_sec > min_sec:
        target = min(max_sec, max(min_sec, target))

    cache = Path(str(cfg.get("cache_dir") or music.parent.parent / "cache"))
    work = work_dir or (cache / "audio_extend" / music.parent.name)
    work.mkdir(parents=True, exist_ok=True)
    out = work / f"{music.stem}_mv{int(target)}s.mp3"

    if out.is_file() and probe_duration(out) >= target - 2:
        meta.update(extended=True, final_duration_sec=round(probe_duration(out), 2), extended_audio=str(out))
        return out, meta

    if mode == "stitch_category":
        result = _stitch_category(music, target, out)
    else:
        result = _loop_audio(music, target, out)

    final_dur = probe_duration(result)
    meta.update(extended=True, final_duration_sec=round(final_dur, 2), extended_audio=str(result), target_sec=target)
    return result, meta
