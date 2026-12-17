"""Post-render quality validation → quality_report.json."""

from __future__ import annotations

import json
import re
from pathlib import Path

from agents.common import get_config, get_logger, log_error, resolve_path, run_cmd, write_json
def report_path(path: Path) -> Path:
    cache = resolve_path("review_dir")
    cache.mkdir(parents=True, exist_ok=True)
    return cache / f"{path.stem}_quality_report.json"


def detect_black_frames(path: Path) -> dict:
    cfg = get_config()
    qc = cfg.get("quality_check") or {}
    threshold = float(qc.get("black_frame_threshold") or 0.98)
    min_dur = float(qc.get("black_duration_sec") or 0.5)
    ff = (cfg.get("ffmpeg") or {}).get("ffmpeg_bin") or "ffmpeg"

    cmd = [
        ff, "-i", str(path),
        "-vf", f"blackdetect=d={min_dur}:pix_th={threshold}",
        "-an", "-f", "null", "-",
    ]
    proc = run_cmd(cmd, timeout=1800)
    stderr = proc.stderr or ""
    blacks = re.findall(r"black_start:([\d.]+)\s+black_end:([\d.]+)", stderr)
    return {
        "black_segments": [{"start": float(a), "end": float(b)} for a, b in blacks],
        "has_long_black": len(blacks) > 0,
    }


def detect_audio(path: Path) -> dict:
    cfg = get_config()
    qc = cfg.get("quality_check") or {}
    min_vol = float(qc.get("min_mean_volume_db") or -50)
    ff = (cfg.get("ffmpeg") or {}).get("ffmpeg_bin") or "ffmpeg"

    cmd = [ff, "-i", str(path), "-af", "volumedetect", "-f", "null", "-"]
    proc = run_cmd(cmd, timeout=600)
    stderr = proc.stderr or ""
    m = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", stderr)
    mean_db = float(m.group(1)) if m else None
    return {
        "mean_volume_db": mean_db,
        "has_audio": mean_db is not None and mean_db > min_vol,
        "silent": mean_db is not None and mean_db <= min_vol,
    }


def check_file_integrity(path: Path) -> dict:
    ffprobe = (get_config().get("ffmpeg") or {}).get("ffprobe_bin") or "ffprobe"
    cmd = [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)]
    proc = run_cmd(cmd, timeout=60)
    ok = proc.returncode == 0 and path.exists() and path.stat().st_size > 1024
    duration = None
    if ok:
        try:
            data = json.loads(proc.stdout or "{}")
            duration = float((data.get("format") or {}).get("duration") or 0)
        except (json.JSONDecodeError, ValueError):
            ok = False
    return {"valid": ok, "duration_sec": duration, "size_bytes": path.stat().st_size if path.exists() else 0}


def run_quality_check(output_path: Path) -> dict:
    """Full quality report for one rendered file."""
    log = get_logger("video-agent.quality_check")
    cfg = get_config()
    min_dur = float((cfg.get("quality_check") or {}).get("min_duration_sec") or 3)

    try:
        integrity = check_file_integrity(output_path)
        black = detect_black_frames(output_path)
        audio = detect_audio(output_path)

        issues: list[str] = []
        if not integrity["valid"]:
            issues.append("corrupt_or_unreadable")
        dur = integrity.get("duration_sec") or 0
        if dur < min_dur:
            issues.append("duration_too_short")
        if black.get("has_long_black"):
            issues.append("black_frames_detected")
        if audio.get("silent"):
            issues.append("no_meaningful_audio")

        report = {
            "file": str(output_path),
            "passed": len(issues) == 0,
            "issues": issues,
            "integrity": integrity,
            "black": black,
            "audio": audio,
        }
        out = report_path(output_path)
        write_json(out, report)
        log.info(
            "quality %s: %s (%s)",
            output_path.name,
            "PASS" if report["passed"] else "FAIL",
            ", ".join(issues) or "ok",
        )
        return report
    except Exception as exc:
        log_error(f"quality_check.run_quality_check({output_path})", exc)
        return {"file": str(output_path), "passed": False, "issues": ["check_error"], "error": str(exc)}


def check_all_outputs() -> list[dict]:
    """Scan output/long and output/shorts for quality reports."""
    log = get_logger("video-agent.quality_check")
    reports: list[dict] = []
    for sub in ("output_long_dir", "output_shorts_dir"):
        d = resolve_path(sub)
        if not d.exists():
            continue
        for mp4 in sorted(d.glob("*.mp4")):
            reports.append(run_quality_check(mp4))
    log.info("quality checked %d file(s)", len(reports))
    return reports
