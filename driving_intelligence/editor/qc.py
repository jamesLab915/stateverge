"""EDIT_QC.json — micro gaps, black frames (sampled), route jumps, GPS breaks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from driving_intelligence.editor.continuity_planner import score_continuity


def run_qc(
    *,
    dest: Path,
    edit_plan: dict[str, Any],
    gps_status: str,
) -> dict[str, Any]:
    from stateverge.autonomous.qc import qc_media

    media = qc_media(dest) if dest.is_file() else {"ok": False, "failures": ["file_missing"]}
    shots = list(edit_plan.get("shots") or [])
    micro = sum(1 for s in shots if float(s.get("duration") or 0) < 8)
    gaps = 0
    for a, b in zip(shots, shots[1:]):
        if float(b["start_time"]) - float(a["end_time"]) > 1.5:
            gaps += 1
    cont = edit_plan.get("continuity") or score_continuity(shots)
    flags: list[str] = []
    if micro:
        flags.append("micro_clips")
    if gaps:
        flags.append("micro_gaps")
    if cont.get("pingpong"):
        flags.append("route_jump")
    if gps_status == "NO_GPS":
        flags.append("gps_absent")  # not a fail — honest
    durs = [float(s.get("duration") or 0) for s in shots]
    median = sorted(durs)[len(durs) // 2] if durs else 0

    black = _sample_black(dest) if dest.is_file() else {"status": "NOT_AVAILABLE"}
    if black.get("likely_black"):
        flags.append("black_frames")

    ok = bool(media.get("ok")) and micro == 0 and not cont.get("pingpong")
    status = "PASS" if ok else ("WARNING" if media.get("ok") else "FAIL")
    return {
        "schema": "EDIT_QC_v3",
        "status": status,
        "ok": ok,
        "media": media,
        "micro_clips": micro,
        "micro_gaps": gaps,
        "median_shot_sec": round(median, 2),
        "n_shots": len(shots),
        "n_edits": max(0, len(shots) - 1),
        "continuity": cont,
        "gps_status": gps_status,
        "black_frames": black,
        "frozen_frames": {"status": "NOT_AVAILABLE"},
        "audio_pop": {"status": "HEURISTIC", "note": "amix used; not waveform-scanned"},
        "abrupt_music_cut": {"status": "HEURISTIC", "note": "shortest flag trims music to video"},
        "duplicate_scene": {"status": "HEURISTIC", "note": "adjacent same scene_ids not expanded"},
        "gps_discontinuity": gps_status == "NO_GPS",
        "flags": flags,
    }


def _sample_black(path: Path) -> dict[str, Any]:
    """Few ffmpeg blackdetect seconds — bounded, not full 4K decode to RAM."""
    import shutil
    import subprocess

    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    try:
        r = subprocess.run(
            [
                ffmpeg, "-hide_banner", "-ss", "5", "-t", "8", "-i", str(path),
                "-vf", "blackdetect=d=0.5:pix_th=0.10", "-an", "-f", "null", "-",
            ],
            capture_output=True, text=True, timeout=90,
        )
        txt = (r.stderr or "") + (r.stdout or "")
        hits = txt.count("black_start")
        return {"status": "OK", "black_start_hits": hits, "likely_black": hits >= 2, "window_sec": 8}
    except Exception as exc:
        return {"status": "NOT_AVAILABLE", "error": repr(exc)}
