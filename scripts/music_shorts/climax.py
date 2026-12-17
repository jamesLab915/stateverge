"""Energy-envelope climax detection for a song / music video.

No heavy deps (numpy only): decode the audio to mono PCM via ffmpeg, build a
1-second RMS energy envelope, smooth it, and pick the start of the
``clip_dur``-second window centred just before the sustained energy peak.

This is intentionally simple and robust. It does NOT do beat/section/onset
analysis (no librosa/essentia); the smoothed RMS peak is a reliable proxy for
the "drop" / chorus climax in vocal and ambient tracks alike.
"""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class ClimaxResult:
    start: float          # clip start (seconds) into the source
    clip_dur: float       # clip duration used
    total: float          # total source audio duration
    peak: float           # detected peak time (seconds)
    method: str           # "energy_envelope" | "fallback_center" | "short_source"


def _decode_mono(path: Path, sr: int) -> np.ndarray:
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    cmd = [
        ffmpeg, "-v", "error", "-i", str(path),
        "-map", "0:a:0", "-ac", "1", "-ar", str(sr),
        "-f", "f32le", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, check=True)
    return np.frombuffer(proc.stdout, dtype="<f4")


def detect_climax(
    path: str | Path,
    clip_dur: float = 30.0,
    *,
    sr: int = 16000,
    smooth_sec: float = 8.0,
    edge_guard_sec: float = 4.0,
    lead_frac: float = 0.4,
) -> ClimaxResult:
    """Find the best ``clip_dur`` window around the energy climax.

    ``lead_frac`` controls how far into the clip the peak lands (0.4 => the peak
    sits ~40% into the clip, so the build-up is included before the drop).
    ``edge_guard_sec`` keeps the peak search away from the intro/outro fades.
    """
    path = Path(path)
    x = _decode_mono(path, sr)
    total = len(x) / sr if sr else 0.0

    if total <= clip_dur or len(x) < sr * 3:
        start = max(0.0, (total - clip_dur) / 2.0)
        return ClimaxResult(round(start, 2), clip_dur, round(total, 2),
                            round(start + clip_dur * lead_frac, 2), "short_source")

    hop = sr  # 1-second frames
    n = len(x) // hop
    frames = x[: n * hop].reshape(n, hop).astype(np.float64)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)

    w = max(1, int(round(smooth_sec)))
    kernel = np.ones(w) / w
    smooth = np.convolve(rms, kernel, mode="same")

    # Restrict the peak search to [edge_guard, total - edge_guard] seconds.
    lo = int(round(edge_guard_sec))
    hi = max(lo + 1, n - int(round(edge_guard_sec)))
    masked = smooth.copy()
    if lo < hi <= n:
        masked[:lo] = -np.inf
        masked[hi:] = -np.inf
    peak_t = float(int(np.argmax(masked)))
    if not np.isfinite(masked[int(peak_t)]):
        peak_t = float(int(np.argmax(smooth)))
        method = "fallback_center"
    else:
        method = "energy_envelope"

    start = peak_t - lead_frac * clip_dur
    start = min(max(0.0, start), max(0.0, total - clip_dur))
    return ClimaxResult(round(start, 2), clip_dur, round(total, 2), round(peak_t, 2), method)


def detect_climax_topk(
    path: str | Path,
    clip_dur: float = 30.0,
    k: int = 3,
    *,
    sr: int = 16000,
    smooth_sec: float = 8.0,
    edge_guard_sec: float = 4.0,
    lead_frac: float = 0.4,
    min_gap_sec: float | None = None,
) -> list[ClimaxResult]:
    """Return up to ``k`` non-overlapping high-energy windows, best first.

    Useful for producing several distinct Shorts from one MV. Windows are kept
    at least ``min_gap_sec`` apart (defaults to ``clip_dur``) so clips do not
    overlap.
    """
    path = Path(path)
    x = _decode_mono(path, sr)
    total = len(x) / sr if sr else 0.0
    if total <= clip_dur or len(x) < sr * 3:
        return [detect_climax(path, clip_dur, sr=sr, smooth_sec=smooth_sec,
                              edge_guard_sec=edge_guard_sec, lead_frac=lead_frac)]
    if min_gap_sec is None:
        min_gap_sec = clip_dur

    hop = sr
    n = len(x) // hop
    frames = x[: n * hop].reshape(n, hop).astype(np.float64)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    w = max(1, int(round(smooth_sec)))
    smooth = np.convolve(rms, np.ones(w) / w, mode="same")

    lo = int(round(edge_guard_sec))
    hi = max(lo + 1, n - int(round(edge_guard_sec)))
    avail = np.full(n, True)
    if lo < hi <= n:
        avail[:lo] = False
        avail[hi:] = False
    else:
        avail[:] = True

    results: list[ClimaxResult] = []
    for _ in range(max(1, k)):
        masked = np.where(avail, smooth, -np.inf)
        if not np.isfinite(masked).any():
            break
        peak_t = int(np.argmax(masked))
        start = peak_t - lead_frac * clip_dur
        start = min(max(0.0, start), max(0.0, total - clip_dur))
        results.append(ClimaxResult(round(start, 2), clip_dur, round(total, 2),
                                    round(float(peak_t), 2), "energy_envelope_topk"))
        g = int(round(min_gap_sec))
        avail[max(0, peak_t - g): min(n, peak_t + g + 1)] = False
    return results


if __name__ == "__main__":
    import argparse
    import json

    ap = argparse.ArgumentParser(description="Detect the energy climax of an audio/video file.")
    ap.add_argument("media", type=Path)
    ap.add_argument("--clip-dur", type=float, default=30.0)
    args = ap.parse_args()
    r = detect_climax(args.media, args.clip_dur)
    print(json.dumps(r.__dict__, ensure_ascii=False, indent=2))
