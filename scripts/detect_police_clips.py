#!/usr/bin/env python3
"""
Scan videos for likely police-car moments (red/blue flash + siren audio).

Does not modify source files. Writes CSV + JSON and review thumbnails.

Example:
  python3 detect_police_clips.py \\
    --roots /Volumes/SV_CACHE/素材 \\
    --detect red_blue_flash,siren \\
    --sample-every 1.0 \\
    --min-score 0.65 \\
    --output /Volumes/SV_CACHE/review_reports/police_clips_scan.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

VIDEO_EXT = {".mp4", ".mov", ".m4v"}
THUMB_ROOT = Path("/Volumes/SV_CACHE/review_reports/police_clip_thumbnails")

# Visual thresholds (tuned for emergency light bars / reflections).
VISUAL_PIXEL_MIN_FRAC = 0.0012
VISUAL_COMBINED_SCALE = 480.0
FLASH_TRANSITION_RATE_MIN = 0.25  # on/off per second for red+blue presence

# Audio siren bands (Hz).
SIREN_BANDS = ((600, 1600), (1200, 3000))
AUDIO_WINDOW_SEC = 1.0

# Clip merge / length.
MERGE_GAP_SEC = 3.0
CLIP_MIN_SEC = 5.0
CLIP_MAX_SEC = 20.0
CLIP_PAD_SEC = 1.5

# Combined score weights (re-normalized per enabled detectors).
WEIGHT_VISUAL = 0.30
WEIGHT_AUDIO = 0.25
WEIGHT_YOLO = 0.45

REPO_ROOT = Path(__file__).resolve().parent.parent
_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))
DEFAULT_YOLO_CONFIG = REPO_ROOT / "config" / "police_yolo_models_v1.json"

try:
    import numpy as np

    HAS_NUMPY = True
except ImportError:
    np = None  # type: ignore
    HAS_NUMPY = False

try:
    import cv2  # type: ignore

    HAS_CV2 = True
except ImportError:
    cv2 = None
    HAS_CV2 = False

try:
    from scipy.signal import welch  # type: ignore

    HAS_SCIPY = True
except ImportError:
    welch = None
    HAS_SCIPY = False

try:
    from PIL import Image

    HAS_PIL = True
except ImportError:
    Image = None
    HAS_PIL = False


def log(msg: str) -> None:
    print(f"[detect_police] {msg}", flush=True)


def ffmpeg_bin() -> str:
    return os.environ.get("FFMPEG_BIN", "ffmpeg").strip() or "ffmpeg"


def ffprobe_bin() -> str:
    return os.environ.get("FFPROBE_BIN", "ffprobe").strip() or "ffprobe"


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _run(cmd: list[str], *, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def probe_duration(path: Path) -> float:
    r = _run(
        [
            ffprobe_bin(),
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        timeout=60,
    )
    try:
        return max(0.0, float((r.stdout or "").strip()))
    except ValueError:
        return 0.0


def iter_videos(roots: list[Path]) -> list[Path]:
    out: list[Path] = []
    for root in roots:
        if not root.is_dir():
            log(f"skip missing root: {root}")
            continue
        for p in root.rglob("*"):
            if not p.is_file():
                continue
            if p.name.startswith("._") or p.name.startswith("."):
                continue
            if p.suffix.lower() not in VIDEO_EXT:
                continue
            out.append(p)
    out.sort(key=lambda x: x.stat().st_mtime if x.exists() else 0, reverse=True)
    return out


def _is_red_pixel(r: int, g: int, b: int) -> bool:
    return r >= 168 and g <= 98 and b <= 98 and (r - g) >= 45 and (r - b) >= 45


def _is_blue_pixel(r: int, g: int, b: int) -> bool:
    return b >= 168 and r <= 98 and g <= 145 and (b - g) >= 28 and (b - r) >= 28


def score_frame_pil(img_path: Path) -> float:
    if not HAS_PIL:
        return 0.0
    try:
        img = Image.open(img_path).convert("RGB")
    except OSError:
        return 0.0
    w, h = img.size
    if w < 32 or h < 32:
        return 0.0
    upper = int(h * 0.65)
    red_n = blue_n = total = 0
    step = 4
    for y in range(0, upper, step):
        for x in range(0, w, step):
            r, g, b = img.getpixel((x, y))
            total += 1
            if _is_red_pixel(r, g, b):
                red_n += 1
            if _is_blue_pixel(r, g, b):
                blue_n += 1
    if total < 50:
        return 0.0
    rf = red_n / total
    bf = blue_n / total
    if rf < VISUAL_PIXEL_MIN_FRAC or bf < VISUAL_PIXEL_MIN_FRAC:
        return 0.0
    return min(1.0, (rf * bf) ** 0.5 * VISUAL_COMBINED_SCALE)


def score_frame_cv2(frame: Any) -> float:
    if not HAS_CV2 or frame is None:
        return 0.0
    h, w = frame.shape[:2]
    upper = int(h * 0.65)
    roi = frame[0:upper:4, 0:w:4]
    r, g, b = roi[:, :, 2], roi[:, :, 1], roi[:, :, 0]
    red_m = (r >= 168) & (g <= 98) & (b <= 98) & ((r.astype(int) - g) >= 45) & ((r.astype(int) - b) >= 45)
    blue_m = (b >= 168) & (r <= 98) & (g <= 145) & ((b.astype(int) - g) >= 28) & ((b.astype(int) - r) >= 28)
    total = red_m.size
    if total < 50:
        return 0.0
    rf = float(red_m.sum()) / total
    bf = float(blue_m.sum()) / total
    if rf < VISUAL_PIXEL_MIN_FRAC or bf < VISUAL_PIXEL_MIN_FRAC:
        return 0.0
    return min(1.0, (rf * bf) ** 0.5 * VISUAL_COMBINED_SCALE)


def extract_frame_ffmpeg(video: Path, t: float, out_jpg: Path) -> bool:
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    r = _run(
        [
            ffmpeg_bin(),
            "-hide_banner",
            "-nostdin",
            "-y",
            "-ss",
            str(max(0.0, t)),
            "-i",
            str(video),
            "-an",
            "-vframes",
            "1",
            "-vf",
            "scale=480:-1",
            "-q:v",
            "6",
            str(out_jpg),
        ],
        timeout=45,
    )
    return r.returncode == 0 and out_jpg.is_file()


def sample_visual_scores(
    video: Path,
    duration: float,
    sample_every: float,
    cache_dir: Path,
) -> list[tuple[float, float]]:
    """Return list of (time_sec, visual_score 0..1)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    times: list[float] = []
    t = 0.0
    while t < duration:
        times.append(t)
        t += sample_every

    scores: list[tuple[float, float]] = []

    if HAS_CV2:
        cap = cv2.VideoCapture(str(video))
        if not cap.isOpened():
            log(f"cv2 open failed, fallback ffmpeg frames: {video.name}")
        else:
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            for ts in times:
                cap.set(cv2.CAP_PROP_POS_MSEC, ts * 1000.0)
                ok, frame = cap.read()
                sc = score_frame_cv2(frame) if ok else 0.0
                scores.append((ts, sc))
            cap.release()
            return scores

    if not HAS_PIL:
        log(
            "WARN: neither cv2 nor PIL available — visual scores will be 0. "
            "Install opencv-python or Pillow for red/blue flash detection."
        )
        return [(ts, 0.0) for ts in times]

    for i, ts in enumerate(times):
        jpg = cache_dir / f"v_{i:06d}.jpg"
        if extract_frame_ffmpeg(video, ts, jpg):
            scores.append((ts, score_frame_pil(jpg)))
        else:
            scores.append((ts, 0.0))
    return scores


def flash_transition_rate(samples: list[tuple[float, float]], t0: float, t1: float) -> float:
    window = [(t, sc) for t, sc in samples if t0 <= t <= t1]
    if len(window) < 3:
        return 0.0
    thr = 0.08
    hits = [sc >= thr for _, sc in window]
    trans = sum(1 for i in range(1, len(hits)) if hits[i] != hits[i - 1])
    span = max(window[-1][0] - window[0][0], 0.5)
    return trans / span


def visual_score_at(samples: list[tuple[float, float]], t: float) -> float:
    if not samples:
        return 0.0
    nearest = min(samples, key=lambda x: abs(x[0] - t))
    peak = max(sc for _, sc in samples)
    local = nearest[1]
    return min(1.0, max(local, peak * 0.85))


def extract_pcm_window(video: Path, start: float, length: float, sr: int = 8000) -> bytes | None:
    cmd = [
        ffmpeg_bin(),
        "-hide_banner",
        "-nostdin",
        "-ss",
        str(max(0.0, start)),
        "-t",
        str(max(0.25, length)),
        "-i",
        str(video),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(sr),
        "-f",
        "s16le",
        "-",
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0 or not r.stdout:
        return None
    return r.stdout


def score_audio_scipy(pcm: bytes, sr: int) -> float:
    if not HAS_NUMPY or not HAS_SCIPY or len(pcm) < sr:
        return 0.0
    samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    if samples.size < sr // 2:
        return 0.0
    freqs, psd = welch(samples, fs=sr, nperseg=min(2048, samples.size))
    total = float(psd.sum()) + 1e-12
    band_scores: list[float] = []
    for lo, hi in SIREN_BANDS:
        mask = (freqs >= lo) & (freqs <= hi)
        if not mask.any():
            band_scores.append(0.0)
            continue
        band_scores.append(float(psd[mask].sum()) / total)
    # Siren: energy in both bands + overall high-frequency presence.
    dual = (band_scores[0] * band_scores[1]) ** 0.5
    hf = float(psd[freqs >= 500].sum()) / total
    # Periodicity proxy: RMS envelope wobble via short frames.
    frame = max(64, sr // 20)
    n_frames = len(samples) // frame
    if n_frames >= 4:
        rms = [float(np.sqrt(np.mean(samples[i * frame : (i + 1) * frame] ** 2))) for i in range(n_frames)]
        mean_r = sum(rms) / len(rms)
        std_r = (sum((x - mean_r) ** 2 for x in rms) / len(rms)) ** 0.5
        wobble = min(1.0, std_r / max(mean_r, 0.02) / 0.55)
    else:
        wobble = 0.0
    raw = dual * 2.2 + hf * 0.35 + wobble * 0.45
    return min(1.0, raw)


def score_audio_ffmpeg_fallback(video: Path, start: float, length: float) -> float:
    """Band-limited RMS wobble when scipy/numpy unavailable."""
    r = _run(
        [
            ffmpeg_bin(),
            "-hide_banner",
            "-nostdin",
            "-ss",
            str(max(0.0, start)),
            "-t",
            str(max(0.5, length)),
            "-i",
            str(video),
            "-vn",
            "-af",
            "highpass=f=500,lowpass=f=3500,astats=metadata=1:reset=0.25",
            "-f",
            "null",
            "-",
        ],
        timeout=45,
    )
    text = (r.stderr or "") + (r.stdout or "")
    rms_vals: list[float] = []
    for line in text.splitlines():
        if "RMS level dB" not in line and "RMS peak dB" not in line:
            continue
        m = re.search(r"-?\d+(?:\.\d+)?", line.split(":")[-1])
        if m:
            try:
                rms_vals.append(float(m.group(0)))
            except ValueError:
                pass
    if len(rms_vals) < 4:
        return 0.0
    mean = sum(rms_vals) / len(rms_vals)
    std = (sum((x - mean) ** 2 for x in rms_vals) / len(rms_vals)) ** 0.5
    loud = max(0.0, min(1.0, (mean + 42.0) / 18.0))
    wobble = max(0.0, min(1.0, std / 7.0))
    return min(1.0, loud * 0.4 + wobble * 0.6)


def score_audio_at(video: Path, t: float, window: float) -> float:
    pcm = extract_pcm_window(video, t, window)
    if pcm and HAS_NUMPY and HAS_SCIPY:
        return score_audio_scipy(pcm, 8000)
    if pcm and HAS_NUMPY and not HAS_SCIPY:
        log("WARN: numpy without scipy — using ffmpeg audio fallback for this window.")
    return score_audio_ffmpeg_fallback(video, t, window)


@dataclass
class SampleHit:
    time: float
    visual: float
    audio: float
    combined: float
    flash_rate: float = 0.0
    yolo: float = 0.0
    yolo_police_car: float = 0.0
    yolo_emergency_lights: float = 0.0
    yolo_nypd_livery: float = 0.0

    @property
    def reason(self) -> str:
        parts: list[str] = []
        if self.yolo >= 0.08:
            parts.append(
                f"yolo={self.yolo:.2f}"
                f"(car={self.yolo_police_car:.2f},lights={self.yolo_emergency_lights:.2f},nypd={self.yolo_nypd_livery:.2f})"
            )
        if self.visual >= 0.08:
            parts.append(f"red_blue_flash={self.visual:.2f}")
        if self.audio >= 0.08:
            parts.append(f"siren={self.audio:.2f}")
        if self.flash_rate >= FLASH_TRANSITION_RATE_MIN:
            parts.append(f"strobe={self.flash_rate:.2f}/s")
        return ";".join(parts) if parts else "low_signal"


@dataclass
class ClipHit:
    source_path: str
    start_time: float
    end_time: float
    score: float
    visual_score: float
    audio_score: float
    reason: str
    thumbnail_path: str = ""
    yolo_score: float = 0.0
    police_car_conf: float = 0.0
    emergency_lights_conf: float = 0.0
    nypd_livery_conf: float = 0.0


def combine_score(
    visual: float,
    audio: float,
    yolo: float,
    *,
    use_visual: bool,
    use_audio: bool,
    use_yolo: bool,
) -> float:
    parts: list[tuple[float, float]] = []
    if use_visual:
        parts.append((visual, WEIGHT_VISUAL))
    if use_audio:
        parts.append((audio, WEIGHT_AUDIO))
    if use_yolo:
        parts.append((yolo, WEIGHT_YOLO))
    if not parts:
        return 0.0
    wsum = sum(w for _, w in parts)
    return min(1.0, sum(v * (w / wsum) for v, w in parts))


def sample_yolo_scores(
    video: Path,
    duration: float,
    sample_every: float,
    stack: Any,
) -> list[tuple[float, float, float, float, float]]:
    """Return (t, yolo_combined, police_car, emergency_lights, nypd_livery) per sample."""
    if not HAS_CV2:
        log("WARN: YOLO needs opencv (cv2) for frame decode.")
        return []
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        return []
    out: list[tuple[float, float, float, float, float]] = []
    t = 0.0
    while t < duration:
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000.0)
        ok, frame = cap.read()
        if ok:
            ys = stack.score_frame(frame)
            out.append((t, ys.combined, ys.police_car, ys.emergency_lights, ys.nypd_livery))
        else:
            out.append((t, 0.0, 0.0, 0.0, 0.0))
        t += sample_every
    cap.release()
    return out


def yolo_score_at(series: list[tuple[float, float, float, float, float]], t: float) -> tuple[float, float, float, float]:
    if not series:
        return 0.0, 0.0, 0.0, 0.0
    nearest = min(series, key=lambda x: abs(x[0] - t))
    peak = max(series, key=lambda x: x[1])
    return (
        max(nearest[1], peak[1] * 0.9),
        max(nearest[2], peak[2] * 0.9),
        max(nearest[3], peak[3] * 0.9),
        max(nearest[4], peak[4] * 0.9),
    )


def detect_samples(
    video: Path,
    duration: float,
    sample_every: float,
    *,
    use_visual: bool,
    use_audio: bool,
    use_yolo: bool,
    cache_dir: Path,
    yolo_stack: Any | None = None,
) -> list[SampleHit]:
    visual_series: list[tuple[float, float]] = []
    if use_visual:
        visual_series = sample_visual_scores(video, duration, sample_every, cache_dir)

    yolo_series: list[tuple[float, float, float, float, float]] = []
    if use_yolo and yolo_stack is not None:
        yolo_series = sample_yolo_scores(video, duration, sample_every, yolo_stack)

    hits: list[SampleHit] = []
    t = 0.0
    while t < duration:
        v_sc = visual_score_at(visual_series, t) if use_visual else 0.0
        a_sc = score_audio_at(video, t, AUDIO_WINDOW_SEC) if use_audio else 0.0
        y_sc, y_car, y_lights, y_nypd = (
            yolo_score_at(yolo_series, t) if use_yolo and yolo_series else (0.0, 0.0, 0.0, 0.0)
        )
        fr = 0.0
        if use_visual and visual_series:
            fr = flash_transition_rate(visual_series, max(0, t - 1.5), min(duration, t + 1.5))
            if v_sc >= 0.08 and fr < FLASH_TRANSITION_RATE_MIN:
                v_sc *= 0.55  # penalize steady red/blue without strobing
        comb = combine_score(
            v_sc, a_sc, y_sc, use_visual=use_visual, use_audio=use_audio, use_yolo=use_yolo
        )
        hits.append(
            SampleHit(
                time=t,
                visual=v_sc,
                audio=a_sc,
                combined=comb,
                flash_rate=fr,
                yolo=y_sc,
                yolo_police_car=y_car,
                yolo_emergency_lights=y_lights,
                yolo_nypd_livery=y_nypd,
            )
        )
        t += sample_every
    return hits


def merge_hits(
    samples: list[SampleHit],
    duration: float,
    min_score: float,
    *,
    use_visual: bool,
    use_audio: bool,
    use_yolo: bool,
) -> list[ClipHit]:
    active = [s for s in samples if s.combined >= min_score * 0.85]
    if use_yolo:
        active = [
            s
            for s in active
            if s.yolo_police_car >= min_score * 0.35
            and (s.yolo_emergency_lights >= min_score * 0.25 or s.yolo_nypd_livery >= min_score * 0.2)
        ]
    if use_visual and use_audio and not use_yolo:
        active = [
            s
            for s in active
            if s.visual >= min_score * 0.45 and s.audio >= min_score * 0.35
        ]
    elif use_visual and not use_yolo:
        active = [s for s in active if s.visual >= min_score * 0.5]
    elif use_audio and not use_yolo:
        active = [s for s in active if s.audio >= min_score * 0.5]

    if not active:
        return []

    groups: list[list[SampleHit]] = [[active[0]]]
    for s in active[1:]:
        if s.time - groups[-1][-1].time <= MERGE_GAP_SEC + 1.0:
            groups[-1].append(s)
        else:
            groups.append([s])

    clips: list[ClipHit] = []
    for gs in groups:
        start = max(0.0, gs[0].time - CLIP_PAD_SEC)
        end = min(duration, gs[-1].time + CLIP_PAD_SEC + 1.0)
        length = end - start
        if length < CLIP_MIN_SEC:
            pad = (CLIP_MIN_SEC - length) * 0.5
            start = max(0.0, start - pad)
            end = min(duration, end + pad)
            length = end - start
        if length > CLIP_MAX_SEC:
            mid = (start + end) * 0.5
            half = CLIP_MAX_SEC * 0.5
            start = max(0.0, mid - half)
            end = min(duration, start + CLIP_MAX_SEC)

        peak = max(gs, key=lambda x: x.combined)
        v_peak = max(s.visual for s in gs)
        a_peak = max(s.audio for s in gs)
        score = max(s.combined for s in gs)
        if score < min_score:
            continue
        y_peak = max(s.yolo for s in gs)
        car_peak = max(s.yolo_police_car for s in gs)
        lights_peak = max(s.yolo_emergency_lights for s in gs)
        nypd_peak = max(s.yolo_nypd_livery for s in gs)
        clips.append(
            ClipHit(
                source_path=str(source_path) if source_path else "",
                start_time=round(start, 2),
                end_time=round(end, 2),
                score=round(score, 4),
                visual_score=round(v_peak, 4),
                audio_score=round(a_peak, 4),
                reason=peak.reason,
                yolo_score=round(y_peak, 4),
                police_car_conf=round(car_peak, 4),
                emergency_lights_conf=round(lights_peak, 4),
                nypd_livery_conf=round(nypd_peak, 4),
            )
        )
    return clips


def save_thumbnail(video: Path, t: float, clip_id: str) -> str:
    THUMB_ROOT.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9._-]+", "_", video.stem)[:60]
    out = THUMB_ROOT / f"{safe}_{clip_id}.jpg"
    if out.is_file():
        return str(out)
    mid = t
    r = _run(
        [
            ffmpeg_bin(),
            "-hide_banner",
            "-nostdin",
            "-y",
            "-ss",
            str(max(0.0, mid)),
            "-i",
            str(video),
            "-an",
            "-vframes",
            "1",
            "-vf",
            "scale=640:-1",
            "-q:v",
            "5",
            str(out),
        ],
        timeout=30,
    )
    if r.returncode == 0 and out.is_file():
        return str(out)
    return ""


def write_csv(path: Path, clips: list[ClipHit]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "source_path",
        "start_time",
        "end_time",
        "score",
        "visual_score",
        "audio_score",
        "yolo_score",
        "police_car_conf",
        "emergency_lights_conf",
        "nypd_livery_conf",
        "reason",
        "thumbnail_path",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for c in clips:
            w.writerow(
                {
                    "source_path": c.source_path,
                    "start_time": c.start_time,
                    "end_time": c.end_time,
                    "score": c.score,
                    "visual_score": c.visual_score,
                    "audio_score": c.audio_score,
                    "yolo_score": c.yolo_score,
                    "police_car_conf": c.police_car_conf,
                    "emergency_lights_conf": c.emergency_lights_conf,
                    "nypd_livery_conf": c.nypd_livery_conf,
                    "reason": c.reason,
                    "thumbnail_path": c.thumbnail_path,
                }
            )


def write_json_report(path: Path, meta: dict[str, Any], clips: list[ClipHit]) -> None:
    payload = {
        **meta,
        "clips": [c.__dict__ for c in clips],
    }
    json_path = path.with_suffix(".json") if path.suffix.lower() == ".csv" else path.parent / (path.stem + ".json")
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def parse_detect_flags(raw: str) -> tuple[bool, bool, bool]:
    parts = {p.strip().lower() for p in raw.split(",") if p.strip()}
    use_visual = "red_blue_flash" in parts or "visual" in parts
    use_audio = "siren" in parts or "audio" in parts
    use_yolo = "yolo" in parts or "police_car" in parts or "nypd" in parts
    if not parts:
        return True, True, False
    return use_visual, use_audio, use_yolo


def load_yolo_stack(config_path: Path, conf: float | None) -> Any | None:
    try:
        from police_yolo import PoliceYoloStack, load_config
    except ImportError as exc:
        log(f"ERROR: cannot import police_yolo: {exc}")
        return None
    cfg = load_config(config_path)
    missing = []
    models_dir = Path(cfg.get("models_dir", REPO_ROOT / "models" / "yolov8"))
    for key, spec in cfg.get("classes", {}).items():
        w = models_dir / spec.get("weights", "")
        if not w.is_file():
            missing.append(str(w))
    if missing:
        log("YOLO weights missing (train & place .pt files):")
        for m in missing:
            log(f"  - {m}")
        return None
    stack = PoliceYoloStack(cfg, conf=conf)
    if not stack.available():
        log("ERROR: no YOLO models loaded.")
        return None
    return stack


def main() -> int:
    ap = argparse.ArgumentParser(description="Detect police-car moments in video libraries.")
    ap.add_argument(
        "--roots",
        nargs="+",
        required=True,
        help="One or more directories to scan recursively.",
    )
    ap.add_argument(
        "--detect",
        default="yolo,red_blue_flash,siren",
        help="Comma-separated: yolo, red_blue_flash, siren, police_car, nypd",
    )
    ap.add_argument(
        "--yolo-config",
        type=Path,
        default=DEFAULT_YOLO_CONFIG,
        help="JSON config for YOLOv8 weights (police_car, emergency_lights, nypd_livery).",
    )
    ap.add_argument("--yolo-conf", type=float, default=None, help="YOLO confidence threshold.")
    ap.add_argument("--sample-every", type=float, default=1.0, help="Sample interval in seconds.")
    ap.add_argument("--min-score", type=float, default=0.65, help="Minimum combined score for a clip.")
    ap.add_argument("--output", type=Path, required=True, help="Output CSV path.")
    ap.add_argument("--max-videos", type=int, default=0, help="Limit videos (0 = all).")
    args = ap.parse_args()

    if not shutil.which(ffmpeg_bin()) or not shutil.which(ffprobe_bin()):
        log("ERROR: ffmpeg and ffprobe must be on PATH.")
        return 1

    use_visual, use_audio, use_yolo = parse_detect_flags(args.detect)
    if not use_visual and not use_audio and not use_yolo:
        log("ERROR: --detect must include yolo, red_blue_flash, and/or siren.")
        return 1

    yolo_stack = None
    if use_yolo:
        yolo_stack = load_yolo_stack(args.yolo_config.expanduser(), args.yolo_conf)
        if yolo_stack is None:
            log("ERROR: --detect yolo requested but models unavailable.")
            return 1
        log("YOLOv8: Police Car + Emergency Lights + NYPD Livery")

    libs = []
    if HAS_CV2:
        libs.append("cv2")
    elif HAS_PIL:
        libs.append("PIL")
    else:
        libs.append("visual=disabled(no cv2/PIL)")
    if HAS_NUMPY and HAS_SCIPY:
        libs.append("numpy+scipy")
    else:
        libs.append("audio=ffmpeg-fallback(no numpy/scipy)")
    log("libraries: " + ", ".join(libs))

    roots = [Path(r).expanduser() for r in args.roots]
    videos = iter_videos(roots)
    if args.max_videos > 0:
        videos = videos[: args.max_videos]

    log(f"scanning {len(videos)} videos under {len(roots)} root(s)")

    all_clips: list[ClipHit] = []
    scanned = 0
    with tempfile.TemporaryDirectory(prefix="police_detect_") as tmp:
        cache_root = Path(tmp)
        for i, video in enumerate(videos, 1):
            dur = probe_duration(video)
            if dur < 5.0:
                continue
            scanned += 1
            if i % 20 == 0 or i == 1:
                log(f"progress {i}/{len(videos)} hits={len(all_clips)}")

            cache = cache_root / f"{i:05d}_{video.stem[:40]}"
            samples = detect_samples(
                video,
                dur,
                max(0.25, float(args.sample_every)),
                use_visual=use_visual,
                use_audio=use_audio,
                use_yolo=use_yolo,
                cache_dir=cache,
                yolo_stack=yolo_stack,
            )
            clips = merge_hits(
                samples,
                dur,
                float(args.min_score),
                use_visual=use_visual,
                use_audio=use_audio,
                use_yolo=use_yolo,
            )
            for j, clip in enumerate(clips):
                thumb_t = (clip.start_time + clip.end_time) * 0.5
                clip.thumbnail_path = save_thumbnail(
                    video, thumb_t, f"{int(clip.start_time * 1000)}_{j}"
                )
                all_clips.append(clip)

    out_csv = args.output.expanduser()
    write_csv(out_csv, all_clips)
    meta = {
        "generated_at": _utc_iso(),
        "roots": [str(r) for r in roots],
        "detect": args.detect,
        "sample_every": args.sample_every,
        "min_score": args.min_score,
        "videos_scanned": scanned,
        "clips_found": len(all_clips),
        "detect_modes": {
            "red_blue_flash": use_visual,
            "siren": use_audio,
            "yolo": use_yolo,
        },
        "yolo_config": str(args.yolo_config) if use_yolo else "",
        "libraries": {
            "cv2": HAS_CV2,
            "pil": HAS_PIL,
            "numpy": HAS_NUMPY,
            "scipy": HAS_SCIPY,
        },
        "thumbnail_dir": str(THUMB_ROOT),
        "csv": str(out_csv),
    }
    write_json_report(out_csv, meta, all_clips)

    log(f"done: {scanned} videos, {len(all_clips)} clips")
    log(f"CSV  → {out_csv}")
    log(f"JSON → {out_csv.with_suffix('.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
