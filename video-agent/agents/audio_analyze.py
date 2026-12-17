"""Silence / low-energy segment detection (Auto-Editor analysis or ffmpeg fallback)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from agents.common import get_config, get_logger, log_error, resolve_path, run_cmd, safe_stem, write_json


def analysis_json_path(path: Path) -> Path:
    cache = resolve_path("cache_dir") / safe_stem(path)
    cache.mkdir(parents=True, exist_ok=True)
    return cache / "audio_analysis.json"


def ffmpeg_silence_detect(path: Path) -> list[dict]:
    """Use ffmpeg silencedetect filter; returns list of silent intervals."""
    log = get_logger("video-agent.audio_analyze")
    cfg = get_config()
    aa = cfg.get("audio_analyze") or {}
    noise_db = int(aa.get("silence_noise_db") or -30)
    min_dur = float(aa.get("silence_min_duration_sec") or 0.5)
    ff = (cfg.get("ffmpeg") or {}).get("ffmpeg_bin") or "ffmpeg"

    cmd = [
        ff, "-i", str(path),
        "-af", f"silencedetect=noise={noise_db}dB:d={min_dur}",
        "-f", "null", "-",
    ]
    proc = run_cmd(cmd, timeout=3600)
    stderr = proc.stderr or ""
    intervals: list[dict] = []
    start = None
    for line in stderr.splitlines():
        m_start = re.search(r"silence_start:\s*([\d.]+)", line)
        m_end = re.search(r"silence_end:\s*([\d.]+)", line)
        if m_start:
            start = float(m_start.group(1))
        elif m_end and start is not None:
            end = float(m_end.group(1))
            intervals.append({"start_sec": start, "end_sec": end, "type": "silence"})
            start = None
    log.info("ffmpeg silence: %s → %d interval(s)", path.name, len(intervals))
    return intervals


def auto_editor_analyze(path: Path) -> list[dict] | None:
    """Run auto-editor --preview / analysis-only; parse JSON if available."""
    log = get_logger("video-agent.audio_analyze")
    cfg = get_config()
    aa = cfg.get("audio_analyze") or {}
    if not aa.get("use_auto_editor", True):
        return None
    bin_name = aa.get("auto_editor_bin") or "auto-editor"
    if not shutil.which(bin_name):
        log.debug("auto-editor not found, using ffmpeg fallback")
        return None

    out_json = analysis_json_path(path).with_name("auto_editor_raw.json")
    cmd = [bin_name, str(path), "--preview", "--output", str(out_json)]
    try:
        proc = run_cmd(cmd, timeout=3600)
        if proc.returncode != 0:
            log.warning("auto-editor failed for %s: %s", path.name, proc.stderr[:500] if proc.stderr else "")
            return None
        if out_json.exists():
            data = json.loads(out_json.read_text(encoding="utf-8"))
            cuts = data.get("cuts") or data.get("silent") or []
            intervals = []
            for item in cuts:
                if isinstance(item, dict):
                    intervals.append({
                        "start_sec": item.get("start") or item.get("start_sec"),
                        "end_sec": item.get("end") or item.get("end_sec"),
                        "type": "auto_editor",
                    })
            return intervals
    except Exception as exc:
        log_error(f"audio_analyze.auto_editor({path})", exc)
    return None


def analyze_audio(path: Path) -> Path | None:
    """Produce audio_analysis.json with silent/low-energy intervals."""
    log = get_logger("video-agent.audio_analyze")
    out = analysis_json_path(path)
    try:
        intervals = auto_editor_analyze(path)
        source = "auto-editor"
        if intervals is None:
            intervals = ffmpeg_silence_detect(path)
            source = "ffmpeg-silencedetect"

        payload = {
            "source": source,
            "file": str(path),
            "intervals": intervals,
            "interval_count": len(intervals),
        }
        write_json(out, payload)
        log.info("audio analysis: %s (%s, %d intervals)", path.name, source, len(intervals))
        return out
    except Exception as exc:
        log_error(f"audio_analyze.analyze_audio({path})", exc)
        return None


def load_silent_intervals(path: Path) -> list[dict]:
    p = analysis_json_path(path)
    if not p.exists():
        return []
    data = json.loads(p.read_text(encoding="utf-8"))
    return data.get("intervals") or []
