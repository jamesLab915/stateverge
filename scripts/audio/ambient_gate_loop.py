"""Detect contaminated audio windows, delete them, loop clean road-bed segments to full duration."""

from __future__ import annotations

import math
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Any

import numpy as np

WINDOW_SEC = 0.5
HOP_SEC = 0.25
MIN_CLEAN_SEC = 0.8
DIRTY_PAD_SEC = 0.12
LOOP_CROSSFADE_SEC = 0.08
ANALYSIS_SR = 8000


def load_mono_f32(path: Path, *, sr: int = ANALYSIS_SR) -> tuple[np.ndarray, int]:
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-nostdin",
        "-i",
        str(path),
        "-ac",
        "1",
        "-ar",
        str(sr),
        "-f",
        "f32le",
        "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, check=False)
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(f"ffmpeg_decode_failed:{path}")
    x = np.frombuffer(proc.stdout, dtype=np.float32)
    return x, sr


def _rms_db(x: np.ndarray) -> float:
    if x.size == 0:
        return -120.0
    rms = float(np.sqrt(np.mean(x * x) + 1e-20))
    return 20.0 * math.log10(rms + 1e-12)


def _crest_db(x: np.ndarray) -> float:
    if x.size == 0:
        return 0.0
    peak = float(np.max(np.abs(x)))
    rms = float(np.sqrt(np.mean(x * x) + 1e-20))
    if rms <= 0:
        return 0.0
    return 20.0 * math.log10((peak + 1e-12) / (rms + 1e-12))


def _hf_emphasis(x: np.ndarray) -> np.ndarray:
    if x.size < 9:
        return x.astype(np.float64)
    k = np.ones(9, dtype=np.float64) / 9.0
    low = np.convolve(x.astype(np.float64), k, mode="same")
    return x.astype(np.float64) - low


def _spectral_flatness(x: np.ndarray) -> float:
    if x.size < 64:
        return 1.0
    win = np.hanning(len(x))
    mag = np.abs(np.fft.rfft(x * win)) + 1e-10
    geo = float(np.exp(np.mean(np.log(mag))))
    arith = float(np.mean(mag))
    return geo / arith if arith > 0 else 1.0


def _zscores(vals: np.ndarray) -> np.ndarray:
    med = float(np.median(vals))
    mad = float(np.median(np.abs(vals - med))) + 1e-9
    return (vals - med) / mad


def analyze_dirty_windows(
    vocals: np.ndarray,
    bed: np.ndarray,
    sr: int,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return per-hop dirty flags and analysis meta."""
    n = min(len(vocals), len(bed))
    vocals = vocals[:n]
    bed = bed[:n]
    win = max(1, int(WINDOW_SEC * sr))
    hop = max(1, int(HOP_SEC * sr))

    hops: list[dict[str, Any]] = []
    v_dbs: list[float] = []
    hf_dbs: list[float] = []
    crests: list[float] = []
    flats: list[float] = []

    for i in range(0, max(1, n - win + 1), hop):
        sl_v = vocals[i : i + win]
        sl_b = bed[i : i + win]
        t = (i + win / 2) / float(sr)
        v_db = _rms_db(sl_v)
        b_db = _rms_db(sl_b)
        hf_db = _rms_db(_hf_emphasis(sl_b).astype(np.float32))
        crest = _crest_db(sl_b)
        flat = _spectral_flatness(sl_b)
        v_ratio = 10.0 ** ((v_db - b_db) / 20.0)

        v_dbs.append(v_db)
        hf_dbs.append(hf_db)
        crests.append(crest)
        flats.append(flat)
        hops.append(
            {
                "t": t,
                "v_db": v_db,
                "b_db": b_db,
                "hf_db": hf_db,
                "crest_db": crest,
                "flatness": flat,
                "v_ratio": v_ratio,
                "dirty": False,
                "reasons": [],
            }
        )

    if not hops:
        return [], {"error": "no_hops"}

    v_arr = np.array(v_dbs)
    hf_z = _zscores(np.array(hf_dbs))
    crest_z = _zscores(np.array(crests))
    flat_arr = np.array(flats)
    ratio_arr = np.array([h["v_ratio"] for h in hops])

    v_thr = float(np.percentile(v_arr, 82))
    ratio_thr = max(0.55, float(np.percentile(ratio_arr, 88)))
    crest_thr = float(np.percentile(np.array(crests), 93))
    flat_thr = float(np.percentile(flat_arr, 18))
    hf_z_thr = 3.2
    crest_z_thr = 2.8

    for idx, h in enumerate(hops):
        reasons: list[str] = []
        # Speech / singing / radio voice — require strong vocal stem dominance.
        if (h["v_db"] > v_thr and h["v_ratio"] > ratio_thr) or (
            h["v_db"] > -24.0 and h["v_ratio"] > 0.75
        ):
            reasons.append("vocals")
        # Music / radio bed — only strongly tonal segments.
        if h["flatness"] < flat_thr and h["b_db"] > -34.0 and h["flatness"] < 0.07:
            reasons.append("music_radio")
        # Metal / tap / mount rattle — top transient spikes only.
        if h["crest_db"] > crest_thr and crest_z[idx] > crest_z_thr:
            reasons.append("transient")
        if hf_z[idx] > hf_z_thr and crest_z[idx] > 2.2 and h["crest_db"] > crest_thr - 1.5:
            reasons.append("hf_rattle")
        # Resonant buzz — narrow tonal HF whine.
        if h["flatness"] < 0.045 and hf_z[idx] > 2.6 and h["b_db"] > -36.0:
            reasons.append("resonance")

        if reasons:
            h["dirty"] = True
            h["reasons"] = reasons

    meta = {
        "hop_count": len(hops),
        "v_thr_db": v_thr,
        "ratio_thr": ratio_thr,
        "crest_thr_db": crest_thr,
        "flat_thr": flat_thr,
        "dirty_hops": sum(1 for h in hops if h["dirty"]),
        "clean_hop_ratio": round(1.0 - sum(1 for h in hops if h["dirty"]) / len(hops), 4),
    }
    return hops, meta


def _merge_dirty_ranges(hops: list[dict[str, Any]], total_sec: float) -> list[tuple[float, float]]:
    if not hops:
        return []
    dirty: list[tuple[float, float]] = []
    half = WINDOW_SEC / 2.0
    for h in hops:
        if not h["dirty"]:
            continue
        t0 = max(0.0, h["t"] - half - DIRTY_PAD_SEC)
        t1 = min(total_sec, h["t"] + half + DIRTY_PAD_SEC)
        if dirty and t0 <= dirty[-1][1]:
            dirty[-1] = (dirty[-1][0], max(dirty[-1][1], t1))
        else:
            dirty.append((t0, t1))
    return dirty


def dirty_ranges_to_clean_ranges(
    dirty: list[tuple[float, float]], total_sec: float
) -> list[tuple[float, float]]:
    if not dirty:
        return [(0.0, total_sec)] if total_sec > 0 else []
    clean: list[tuple[float, float]] = []
    cur = 0.0
    for d0, d1 in sorted(dirty):
        if d0 > cur and d0 - cur >= MIN_CLEAN_SEC:
            clean.append((cur, d0))
        cur = max(cur, d1)
    if total_sec - cur >= MIN_CLEAN_SEC:
        clean.append((cur, total_sec))
    return clean


def rank_clean_ranges(
    clean: list[tuple[float, float]], bed: np.ndarray, sr: int
) -> list[tuple[float, float, float]]:
    """Return (start, end, score) sorted best-first."""
    ranked: list[tuple[float, float, float]] = []
    for t0, t1 in clean:
        i0 = max(0, int(t0 * sr))
        i1 = min(len(bed), int(t1 * sr))
        sl = bed[i0:i1]
        if sl.size < int(MIN_CLEAN_SEC * sr * 0.5):
            continue
        b_db = _rms_db(sl)
        crest = _crest_db(sl)
        flat = _spectral_flatness(sl)
        score = 0.0
        if -40.0 <= b_db <= -18.0:
            score += 30.0 - abs(b_db + 28.0)
        score += max(0.0, 18.0 - crest)
        score += min(10.0, flat * 20.0)
        ranked.append((t0, t1, score))
    ranked.sort(key=lambda x: x[2], reverse=True)
    return ranked


def _run_ffmpeg(cmd: list[str], *, timeout: float) -> bool:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
        return r.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return False


def build_looped_ambient(
    source_wav: Path,
    clean_ranges: list[tuple[float, float, float]],
    target_duration: float,
    out_wav: Path,
    *,
    timeout: float,
) -> tuple[bool, dict[str, Any]]:
    """Extract clean ranges, concat, loop to target duration."""
    info: dict[str, Any] = {"target_duration_sec": target_duration}
    if not clean_ranges:
        info["error"] = "no_clean_ranges"
        return False, info

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ambient_gate_") as tmpdir:
        tmp = Path(tmpdir)
        parts: list[Path] = []
        clean_dur = 0.0
        # Prefer best segments first, then fill with others in time order for variety.
        ordered = sorted(clean_ranges, key=lambda x: x[2], reverse=True)
        time_order = sorted((r[0], r[1], r[2]) for r in clean_ranges)

        seen: set[tuple[float, float]] = set()
        for t0, t1, _ in ordered + time_order:
            key = (round(t0, 3), round(t1, 3))
            if key in seen:
                continue
            seen.add(key)
            dur = t1 - t0
            if dur < MIN_CLEAN_SEC:
                continue
            part = tmp / f"clean_{len(parts):04d}.wav"
            cmd = [
                "ffmpeg",
                "-hide_banner",
                "-nostdin",
                "-y",
                "-ss",
                f"{t0:.4f}",
                "-t",
                f"{dur:.4f}",
                "-i",
                str(source_wav),
                "-ac",
                "2",
                "-ar",
                "48000",
                str(part),
            ]
            if not _run_ffmpeg(cmd, timeout=timeout):
                continue
            if part.is_file() and part.stat().st_size > 256:
                parts.append(part)
                clean_dur += dur

        info["clean_pool_sec"] = round(clean_dur, 3)
        info["clean_part_count"] = len(parts)
        if not parts or clean_dur < MIN_CLEAN_SEC:
            info["error"] = "clean_pool_empty"
            return False, info

        pool = tmp / "clean_pool.wav"
        if len(parts) == 1:
            pool = parts[0]
        else:
            lst = tmp / "concat.txt"
            lst.write_text("\n".join(f"file '{p.name}'" for p in parts), encoding="utf-8")
            cmd = [
                "ffmpeg",
                "-hide_banner",
                "-nostdin",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(lst),
                "-ac",
                "2",
                "-ar",
                "48000",
                str(pool),
            ]
            if not _run_ffmpeg(cmd, timeout=timeout) or not pool.is_file():
                info["error"] = "concat_pool_failed"
                return False, info

        cf = LOOP_CROSSFADE_SEC
        af = (
            f"afade=t=in:ss=0:d={cf:.3f},"
            f"afade=t=out:st={max(0.0, target_duration - cf):.3f}:d={cf:.3f},"
            "highpass=f=60,lowpass=f=14000"
        )
        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-nostdin",
            "-y",
            "-stream_loop",
            "-1",
            "-i",
            str(pool),
            "-t",
            f"{target_duration:.3f}",
            "-af",
            af,
            "-ac",
            "2",
            "-ar",
            "48000",
            str(out_wav),
        ]
        ok = _run_ffmpeg(cmd, timeout=timeout) and out_wav.is_file() and out_wav.stat().st_size > 1024
        info["looped"] = ok
        return ok, info


def gate_loop_from_stems(
    *,
    no_vocals_wav: Path,
    vocals_wav: Path,
    target_duration: float,
    out_wav: Path,
    ffmpeg_timeout: float,
) -> tuple[bool, dict[str, Any]]:
    """Full gate+loop pipeline from Demucs stems."""
    report: dict[str, Any] = {
        "mode": "gate_loop_v3",
        "no_vocals": str(no_vocals_wav),
        "vocals": str(vocals_wav),
    }
    try:
        bed, sr = load_mono_f32(no_vocals_wav)
        vocals, _ = load_mono_f32(vocals_wav, sr=sr)
    except RuntimeError as e:
        report["error"] = str(e)
        return False, report

    total_sec = len(bed) / float(sr)
    if target_duration <= 0:
        target_duration = total_sec
    report["source_duration_sec"] = round(total_sec, 3)

    hops, meta = analyze_dirty_windows(vocals, bed, sr)
    report["analysis"] = meta
    dirty = _merge_dirty_ranges(hops, total_sec)
    clean = dirty_ranges_to_clean_ranges(dirty, total_sec)
    ranked = rank_clean_ranges(clean, bed, sr)
    report["dirty_range_count"] = len(dirty)
    report["clean_range_count"] = len(clean)
    report["clean_ranked_count"] = len(ranked)
    report["deleted_sec"] = round(sum(d1 - d0 for d0, d1 in dirty), 3)
    report["kept_raw_sec"] = round(sum(t1 - t0 for t0, t1, _ in ranked), 3)

    ok, loop_info = build_looped_ambient(
        no_vocals_wav,
        ranked,
        target_duration,
        out_wav,
        timeout=ffmpeg_timeout,
    )
    report.update(loop_info)
    return ok, report
