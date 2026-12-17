#!/usr/bin/env python3
"""Batch ambient audio: Demucs stems → gate-loop (delete bad, loop clean bed) or legacy scrub."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parent.parent.parent
_SRC = _REPO / "src"
_SCRIPTS_AUDIO = Path(__file__).resolve().parent
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
if str(_SCRIPTS_AUDIO) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_AUDIO))

from ambient_gate_loop import gate_loop_from_stems  # noqa: E402

from utils.demucs_run import (  # noqa: E402
    clamp_demucs_segment,
    demucs_executable,
    demucs_fallback_segments,
    effective_demucs_segment_request,
    run_demucs_long_audio,
)

FFMPEG = os.environ.get("FFMPEG_BIN") or shutil.which("ffmpeg") or "ffmpeg"
FFPROBE = os.environ.get("FFPROBE_BIN") or shutil.which("ffprobe") or "ffprobe"

# Mild ambient chain + transient scrub (metal clicks, taps, phone-mount rattle).
# adeclick: impulsive spikes; HF fast compressor: rattles/bangs without killing engine/tire bed.
AMBIENT_FILTER_COMPLEX = (
    "[0:a]highpass=f=60,"
    "adeclick=t=4.5:b=4:w=60:o=75,"
    "asplit=2[loin][hiin];"
    "[loin]lowpass=f=2200[lo];"
    "[hiin]highpass=f=2200,acompressor=threshold=-20dB:ratio=6:attack=1:release=150[hi];"
    "[lo][hi]amix=inputs=2:duration=longest:normalize=0[mx];"
    "[mx]lowpass=f=14000,afftdn=nf=-28:nr=6,loudnorm=I=-20:TP=-2:LRA=11[aout]"
)
AMBIENT_CHAIN_VERSION = "v3_gate_loop_delete"
LEGACY_CHAIN_VERSION = "v2_transient_scrub"

PREVIEW_TARGET_SEC = 300.0
SEGMENT_WINDOW_SEC = 15.0
SEGMENT_STRIDE_SEC = 30.0
SEGMENT_CROSSFADE_SEC = 2.0
MAX_WINDOWS_PER_FILE = 12


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_cmd(cmd: list[str], *, timeout: float) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    except FileNotFoundError:
        return 127, "executable_not_found"
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    tail = ((r.stderr or "") + "\n" + (r.stdout or ""))[-12000:]
    return r.returncode, tail


def probe_duration(path: Path) -> float:
    cmd = [
        FFPROBE,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    rc, out = run_cmd(cmd, timeout=60.0)
    if rc != 0:
        return 0.0
    try:
        return max(0.0, float(out.strip().splitlines()[0]))
    except (ValueError, IndexError):
        return 0.0


def find_driving_videos(air_dir: Path, import_date: str) -> list[Path]:
    """Videos imported on ``import_date`` (YYYY-MM-DD) with 2026_06_06-style drive prefix."""
    day_token = import_date.replace("-", "_")
    pattern = re.compile(rf"^{re.escape(day_token)}_\d{{2}}_\d{{2}}_\d{{2}}_", re.I)
    vids: list[Path] = []
    for ext in ("*.MOV", "*.mov", "*.MP4", "*.mp4", "*.MKV", "*.mkv"):
        for p in air_dir.glob(ext):
            if not pattern.match(p.name):
                continue
            try:
                mtime = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d")
            except OSError:
                continue
            if mtime != import_date:
                continue
            vids.append(p)
    vids.sort(key=lambda x: x.name)
    return vids


def extract_wav(video: Path, wav_out: Path, *, timeout: float) -> bool:
    wav_out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG,
        "-hide_banner",
        "-nostdin",
        "-y",
        "-i",
        str(video),
        "-vn",
        "-ac",
        "2",
        "-ar",
        "44100",
        str(wav_out),
    ]
    rc, _ = run_cmd(cmd, timeout=timeout)
    return rc == 0 and wav_out.is_file() and wav_out.stat().st_size > 1024


def find_vocals_stem(demucs_root: Path, track_stem: str) -> Path | None:
    candidates = [
        demucs_root / "htdemucs" / track_stem / "vocals.wav",
    ]
    try:
        for p in demucs_root.rglob("vocals.wav"):
            if p not in candidates:
                candidates.append(p)
    except OSError:
        pass
    for c in candidates:
        if c.is_file() and c.stat().st_size > 1024:
            return c
    return None


def find_no_vocals_stem(demucs_root: Path, track_stem: str) -> Path | None:
    candidates = [
        demucs_root / "htdemucs" / track_stem / "no_vocals.wav",
    ]
    try:
        for p in demucs_root.rglob("no_vocals.wav"):
            if p not in candidates:
                candidates.append(p)
    except OSError:
        pass
    for c in candidates:
        if c.is_file() and c.stat().st_size > 1024:
            return c
    return None


def clean_ambient_wav(no_vocals: Path, out_wav: Path, *, timeout: float) -> bool:
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        FFMPEG,
        "-hide_banner",
        "-nostdin",
        "-y",
        "-i",
        str(no_vocals),
        "-filter_complex",
        AMBIENT_FILTER_COMPLEX,
        "-map",
        "[aout]",
        "-ac",
        "2",
        "-ar",
        "48000",
        str(out_wav),
    ]
    rc, _ = run_cmd(cmd, timeout=timeout)
    return rc == 0 and out_wav.is_file() and out_wav.stat().st_size > 1024


def _segment_stats(wav: Path, start: float, dur: float) -> dict[str, float] | None:
    """Return mean/max volume dB for a window via ffmpeg astats."""
    cmd = [
        FFMPEG,
        "-hide_banner",
        "-nostdin",
        "-ss",
        f"{start:.3f}",
        "-t",
        f"{dur:.3f}",
        "-i",
        str(wav),
        "-af",
        "astats=metadata=1:reset=1,ametadata=print:file=-",
        "-f",
        "null",
        "-",
    ]
    rc, out = run_cmd(cmd, timeout=120.0)
    if rc != 0:
        return None
    mean_vals: list[float] = []
    peak_vals: list[float] = []
    for line in out.splitlines():
        if "Overall.RMS_level=" in line:
            m = re.search(r"Overall\.RMS_level=(-?\d+\.?\d*)", line)
            if m:
                mean_vals.append(float(m.group(1)))
        elif "Overall.Peak_level=" in line:
            m = re.search(r"Overall\.Peak_level=(-?\d+\.?\d*)", line)
            if m:
                peak_vals.append(float(m.group(1)))
        elif "RMS level dB" in line or "RMS difference dB" in line:
            m = re.search(r"(-?\d+\.?\d*)", line.split("=")[-1] if "=" in line else line)
            if m:
                mean_vals.append(float(m.group(1)))
        elif "Peak level dB" in line or "Peak_level=" in line:
            m = re.search(r"(-?\d+\.?\d*)", line.split("=")[-1] if "=" in line else line)
            if m:
                peak_vals.append(float(m.group(1)))
    if not mean_vals:
        return None
    mean_db = mean_vals[-1] if mean_vals else sum(mean_vals) / len(mean_vals)
    peak_db = max(peak_vals) if peak_vals else mean_db + 6.0
    crest = peak_db - mean_db
    return {"mean_db": mean_db, "peak_db": peak_db, "crest_db": crest}


def score_segment(stats: dict[str, float]) -> float:
    """Higher = more stable, comfortable ambient bed."""
    mean_db = stats["mean_db"]
    crest = stats["crest_db"]
    score = 0.0
    # Prefer moderate loudness (not silent, not clipping).
    if -38.0 <= mean_db <= -16.0:
        score += 40.0 - abs(mean_db + 26.0) * 1.2
    else:
        score -= 20.0
    # Low crest = steady ambience; high crest = speech / metal / mount rattle.
    if crest <= 10.0:
        score += 35.0 - crest
    elif crest <= 14.0:
        score += 12.0 - (crest - 10.0) * 2.0
    else:
        score -= (crest - 14.0) * 3.5
    return score


def collect_segment_candidates(wav: Path, source_name: str) -> list[dict[str, Any]]:
    total = probe_duration(wav)
    if total < SEGMENT_WINDOW_SEC:
        return []
    out: list[dict[str, Any]] = []
    start = 0.0
    windows = 0
    while start + SEGMENT_WINDOW_SEC <= total and windows < MAX_WINDOWS_PER_FILE:
        stats = _segment_stats(wav, start, SEGMENT_WINDOW_SEC)
        if stats:
            out.append(
                {
                    "source": source_name,
                    "wav": str(wav),
                    "start": start,
                    "duration": SEGMENT_WINDOW_SEC,
                    "score": score_segment(stats),
                    **stats,
                }
            )
        start += SEGMENT_STRIDE_SEC
        windows += 1
    return out


def build_preview_mix(clean_wavs: list[Path], out_path: Path, *, timeout: float) -> bool:
    """Pick best stable segments and concat to ~5 min with crossfades."""
    if not clean_wavs:
        return False
    candidates: list[dict[str, Any]] = []
    for w in clean_wavs:
        candidates.extend(collect_segment_candidates(w, w.stem))

    candidates.sort(key=lambda x: float(x["score"]), reverse=True)
    if not candidates:
        return False

    selected: list[dict[str, Any]] = []
    used_sources: dict[str, int] = {}
    target = PREVIEW_TARGET_SEC

    for cand in candidates:
        if sum(float(s["duration"]) for s in selected) >= target:
            break
        src = cand["source"]
        # Spread picks across sources for variety.
        if used_sources.get(src, 0) >= 4:
            continue
        selected.append(cand)
        used_sources[src] = used_sources.get(src, 0) + 1

    if not selected:
        selected = candidates[: max(1, int(target / SEGMENT_WINDOW_SEC))]

    # Trim last segment if over target.
    running = 0.0
    trimmed: list[dict[str, Any]] = []
    for seg in selected:
        if running >= target:
            break
        remain = target - running
        dur = min(float(seg["duration"]), remain)
        trimmed.append({**seg, "duration": dur})
        running += dur

    if not trimmed:
        return False

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ambient_preview_") as tmpdir:
        tmp = Path(tmpdir)
        part_paths: list[Path] = []
        for i, seg in enumerate(trimmed):
            part = tmp / f"part_{i:03d}.wav"
            cmd = [
                FFMPEG,
                "-hide_banner",
                "-nostdin",
                "-y",
                "-ss",
                f"{float(seg['start']):.3f}",
                "-t",
                f"{float(seg['duration']):.3f}",
                "-i",
                seg["wav"],
                "-ac",
                "2",
                "-ar",
                "48000",
                str(part),
            ]
            rc, _ = run_cmd(cmd, timeout=timeout)
            if rc == 0 and part.is_file():
                part_paths.append(part)

        if not part_paths:
            return False

        if len(part_paths) == 1:
            shutil.copy2(part_paths[0], out_path)
            return out_path.is_file()

        # Build crossfade filter chain.
        inputs: list[str] = []
        for p in part_paths:
            inputs.extend(["-i", str(p)])

        n = len(part_paths)
        cf = SEGMENT_CROSSFADE_SEC
        if n == 2:
            fc = f"[0:a][1:a]acrossfade=d={cf}:c1=tri:c2=tri[aout]"
        else:
            fc = f"[0:a][1:a]acrossfade=d={cf}:c1=tri:c2=tri[a01]"
            for j in range(2, n):
                prev = f"a{j-1:02d}" if j > 2 else "a01"
                nxt = f"a{j:02d}" if j < n - 1 else "aout"
                fc += f";[{prev}][{j}:a]acrossfade=d={cf}:c1=tri:c2=tri[{nxt}]"

        cmd = [
            FFMPEG,
            "-hide_banner",
            "-nostdin",
            "-y",
            *inputs,
            "-filter_complex",
            fc,
            "-map",
            "[aout]",
            "-ac",
            "2",
            "-ar",
            "48000",
            str(out_path),
        ]
        rc, _ = run_cmd(cmd, timeout=timeout)
        if rc != 0 or not out_path.is_file():
            # Fallback: simple concat.
            list_file = tmp / "concat.txt"
            list_file.write_text("\n".join(f"file '{p}'" for p in part_paths), encoding="utf-8")
            cmd2 = [
                FFMPEG,
                "-hide_banner",
                "-nostdin",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_file),
                "-ac",
                "2",
                "-ar",
                "48000",
                str(out_path),
            ]
            rc2, _ = run_cmd(cmd2, timeout=timeout)
            return rc2 == 0 and out_path.is_file()
        return True


def process_one(
    video: Path,
    out_dir: Path,
    work_dir: Path,
    *,
    mode: str,
    model: str,
    device: str,
    demucs_timeout: float,
    ffmpeg_timeout: float,
    skip_existing: bool,
    force_reprocess_clean: bool,
    reuse_demucs_stems: bool,
) -> dict[str, Any]:
    chain_version = AMBIENT_CHAIN_VERSION if mode == "gate-loop" else LEGACY_CHAIN_VERSION
    stem = video.stem
    out_wav = out_dir / f"{stem}_ambient_clean.wav"
    result: dict[str, Any] = {
        "input": str(video),
        "output": str(out_wav),
        "status": "pending",
        "duration_sec": probe_duration(video),
        "mode": mode,
        "chain_version": chain_version,
    }

    if (
        skip_existing
        and not force_reprocess_clean
        and out_wav.is_file()
        and out_wav.stat().st_size > 1024
    ):
        result["status"] = "skipped_existing"
        return result

    job_work = work_dir / stem
    job_work.mkdir(parents=True, exist_ok=True)
    raw_wav = job_work / "extracted.wav"
    demucs_root = job_work / "demucs_out"
    no_vocals = find_no_vocals_stem(demucs_root, raw_wav.stem) if reuse_demucs_stems else None
    vocals = find_vocals_stem(demucs_root, raw_wav.stem) if reuse_demucs_stems else None

    if no_vocals is None or (mode == "gate-loop" and vocals is None):
        if not raw_wav.is_file() or raw_wav.stat().st_size < 1024:
            if not extract_wav(video, raw_wav, timeout=ffmpeg_timeout):
                result["status"] = "failed_extract"
                return result

        seg_req = effective_demucs_segment_request(model, None)
        seg_used, _ = clamp_demucs_segment(model, seg_req)
        demucs_log = job_work / "demucs.log"
        ok, demucs_meta = run_demucs_long_audio(
            demucs_exe=demucs_executable(),
            wav_in=raw_wav,
            out_parent=demucs_root,
            model=model,
            device=device,
            segment_requested=seg_req,
            segment_primary=seg_used,
            shifts=0,
            timeout_sec=demucs_timeout,
            dry_run=False,
            log_file=demucs_log,
            fallback_segments=demucs_fallback_segments(model),
        )
        result["demucs"] = demucs_meta
        if not ok:
            result["status"] = "failed_demucs"
            return result

        no_vocals = find_no_vocals_stem(demucs_root, raw_wav.stem)
        vocals = find_vocals_stem(demucs_root, raw_wav.stem)
        if not no_vocals:
            result["status"] = "failed_no_stem"
            return result
        if mode == "gate-loop" and not vocals:
            result["status"] = "failed_vocals_stem"
            return result
    else:
        result["demucs"] = {
            "status": "reused_existing_stem",
            "no_vocals": str(no_vocals),
            "vocals": str(vocals) if vocals else None,
        }

    if mode == "gate-loop":
        if not vocals:
            result["status"] = "failed_vocals_stem"
            return result
        ok, gate_report = gate_loop_from_stems(
            no_vocals_wav=no_vocals,
            vocals_wav=vocals,
            target_duration=float(result["duration_sec"]),
            out_wav=out_wav,
            ffmpeg_timeout=ffmpeg_timeout,
        )
        result["gate_loop"] = gate_report
        if not ok:
            result["status"] = "failed_gate_loop"
            return result
    elif not clean_ambient_wav(no_vocals, out_wav, timeout=ffmpeg_timeout):
        result["status"] = "failed_clean"
        return result

    result["status"] = "ok"
    result["no_vocals_stem"] = str(no_vocals)
    if vocals:
        result["vocals_stem"] = str(vocals)
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--air-dir", type=Path, default=Path("/Volumes/SV_CACHE/air"))
    ap.add_argument(
        "--output-dir",
        type=Path,
        default=Path("/Volumes/SV_CACHE/audio_cleaned/2026_06_06"),
    )
    ap.add_argument("--import-date", default="2026-06-06")
    ap.add_argument(
        "--mode",
        choices=("gate-loop", "scrub"),
        default="gate-loop",
        help="gate-loop: delete contaminated windows, loop clean bed to full length; "
        "scrub: legacy Demucs + light denoise.",
    )
    ap.add_argument("--model", default="htdemucs")
    ap.add_argument("--demucs-device", default="cpu")
    ap.add_argument("--demucs-timeout", type=float, default=14400.0)
    ap.add_argument("--ffmpeg-timeout", type=float, default=7200.0)
    ap.add_argument("--skip-existing", action="store_true", default=True)
    ap.add_argument("--no-skip-existing", action="store_false", dest="skip_existing")
    ap.add_argument(
        "--force-reprocess-clean",
        action="store_true",
        help="Re-run ambient clean even when output WAV exists (reuse Demucs stems when present).",
    )
    ap.add_argument(
        "--reuse-demucs-stems",
        action="store_true",
        default=True,
        help="Skip extract/Demucs when no_vocals stem already exists under _work.",
    )
    ap.add_argument("--no-reuse-demucs-stems", action="store_false", dest="reuse_demucs_stems")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    air_dir = args.air_dir.expanduser().resolve()
    out_dir = args.output_dir.expanduser().resolve()
    work_dir = out_dir / "_work"
    report_path = out_dir / "batch_ambient_clean_report.json"

    videos = find_driving_videos(air_dir, args.import_date)
    report: dict[str, Any] = {
        "timestamp": _utc_iso(),
        "air_dir": str(air_dir),
        "output_dir": str(out_dir),
        "import_date": args.import_date,
        "video_count": len(videos),
        "videos": [str(v) for v in videos],
        "results": [],
        "total_duration_sec": 0.0,
        "output_files": [],
        "preview_mix": str(out_dir / "ambient_preview_mix.wav"),
        "ambient_chain_version": AMBIENT_CHAIN_VERSION if args.mode == "gate-loop" else LEGACY_CHAIN_VERSION,
        "mode": args.mode,
        "ambient_filter_complex": AMBIENT_FILTER_COMPLEX if args.mode == "scrub" else "gate_loop_delete_and_loop",
    }

    if not videos:
        report["status"] = "no_videos_found"
        out_dir.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1

    report["total_duration_sec"] = sum(probe_duration(v) for v in videos)

    if args.dry_run:
        report["status"] = "dry_run"
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    out_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    clean_outputs: list[Path] = []
    for i, video in enumerate(videos, 1):
        print(f"[{i}/{len(videos)}] {video.name}", flush=True)
        res = process_one(
            video,
            out_dir,
            work_dir,
            mode=args.mode,
            model=args.model,
            device=args.demucs_device,
            demucs_timeout=args.demucs_timeout,
            ffmpeg_timeout=args.ffmpeg_timeout,
            skip_existing=args.skip_existing,
            force_reprocess_clean=args.force_reprocess_clean,
            reuse_demucs_stems=args.reuse_demucs_stems,
        )
        report["results"].append(res)
        out_p = Path(res["output"])
        if res["status"] in ("ok", "skipped_existing") and out_p.is_file():
            clean_outputs.append(out_p)
        # Incremental report save.
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    preview_path = out_dir / "ambient_preview_mix.wav"
    preview_ok = build_preview_mix(clean_outputs, preview_path, timeout=args.ffmpeg_timeout)
    report["preview_mix_ok"] = preview_ok
    report["preview_mix_duration_sec"] = probe_duration(preview_path) if preview_ok else 0.0

    ok_count = sum(1 for r in report["results"] if r["status"] in ("ok", "skipped_existing"))
    report["status"] = "complete" if ok_count == len(videos) else "partial"
    report["output_files"] = sorted(str(p) for p in clean_outputs)
    if preview_ok:
        report["output_files"].append(str(preview_path))

    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== DONE ===", flush=True)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if ok_count == len(videos) else 2


if __name__ == "__main__":
    sys.exit(main())
