"""Song evaluation — multi-axis SONG_SCORECARD + REJECT_REASON."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from agents.music_label_agent.assets import assert_production_asset


def _probe_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe") or "ffprobe"
    r = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        return float((r.stdout or "0").strip())
    except ValueError:
        return 0.0


def _rms_loudness_proxy(path: Path) -> float:
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    r = subprocess.run(
        [
            ffmpeg, "-i", str(path), "-af", "volumedetect", "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    text = (r.stderr or "") + (r.stdout or "")
    for line in text.splitlines():
        if "mean_volume:" in line:
            try:
                return float(line.split("mean_volume:")[1].split("dB")[0].strip())
            except ValueError:
                pass
    return -20.0


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, v))


def evaluate_song(
    path: Path,
    *,
    strategy: dict[str, Any],
    catalog_meta: dict[str, Any] | None = None,
    song_id: str | None = None,
) -> dict[str, Any]:
    """Return SONG_SCORECARD for one candidate."""
    assert_production_asset(path, context="song_evaluation")
    catalog_meta = catalog_meta or {}
    dur = _probe_duration(path)
    loud = _rms_loudness_proxy(path)

    axes = catalog_meta.get("differentiation_axes") or {}
    target_bpm = int(strategy.get("bpm_target") or 140)
    actual_bpm = int(axes.get("bpm") or target_bpm)
    bpm_delta = abs(actual_bpm - target_bpm)

    # Dimension scores 0-1
    technical_quality = _clamp(0.5 + (0.1 if dur >= 60 else -0.2) + (0.1 if loud > -18 else 0))
    trend_fit = _clamp(0.6 if not strategy.get("ignore_external_trend") else 0.45)
    strategy_fit = _clamp(1.0 - bpm_delta / 30.0)
    hook_strength = _clamp(0.55 + (0.15 if axes.get("hook") else 0))
    intro_strength = _clamp(0.6 if dur >= 90 else 0.45)
    structural_progression = _clamp(0.58 + (0.1 if axes.get("arrangement") else 0))
    energy_match = _clamp(0.5 + (0.2 if str(strategy.get("energy_shape", "")).split("_")[0] in str(axes.get("energy", "")) else 0))
    vocal_quality = _clamp(0.7 if strategy.get("vocal_strategy") == "instrumental" else 0.5)
    memorability_proxy = _clamp(0.5 + (0.2 if catalog_meta.get("song_title") else 0))
    visual_matchability = _clamp(0.55 + (0.2 if axes.get("scene") and strategy.get("visual_strategy") else 0.1))
    novelty = _clamp(0.65 if axes else 0.5)
    similarity_risk = _clamp(0.15)  # originals from catalog / suno
    historical_fit = _clamp(0.5 + (0.15 if strategy.get("experiment_type") == "EXPLOIT" else 0))

    weights = {
        "technical_quality": 0.12,
        "strategy_fit": 0.14,
        "hook_strength": 0.12,
        "intro_strength": 0.08,
        "visual_matchability": 0.12,
        "novelty": 0.10,
        "similarity_risk": -0.15,
        "memorability_proxy": 0.08,
        "energy_match": 0.08,
        "trend_fit": 0.06,
        "structural_progression": 0.05,
        "vocal_quality": 0.05,
        "historical_fit": 0.05,
    }
    dims = {
        "technical_quality": technical_quality,
        "trend_fit": trend_fit,
        "strategy_fit": strategy_fit,
        "hook_strength": hook_strength,
        "intro_strength": intro_strength,
        "structural_progression": structural_progression,
        "energy_match": energy_match,
        "vocal_quality": vocal_quality,
        "memorability_proxy": memorability_proxy,
        "visual_matchability": visual_matchability,
        "novelty": novelty,
        "similarity_risk": similarity_risk,
        "historical_fit": historical_fit,
    }
    composite = sum(dims[k] * w for k, w in weights.items())
    composite = _clamp(composite)

    reject_reasons: list[str] = []
    if technical_quality < 0.4:
        reject_reasons.append("technical_failure")
    if intro_strength < 0.45:
        reject_reasons.append("weak_intro")
    if hook_strength < 0.45:
        reject_reasons.append("late_hook")
    if energy_match < 0.4:
        reject_reasons.append("flat_energy")
    if strategy_fit < 0.4:
        reject_reasons.append("strategy_mismatch")
    if visual_matchability < 0.4:
        reject_reasons.append("visual_mismatch")
    if similarity_risk > 0.7:
        reject_reasons.append("similarity_risk")
    if dur < 45:
        reject_reasons.append("too_short")

    passed = composite >= 0.55 and not reject_reasons

    return {
        "song_id": song_id or path.stem,
        "path": str(path),
        "song_title": catalog_meta.get("song_title") or path.stem,
        "duration_sec": round(dur, 2),
        "dimensions": {k: round(v, 3) for k, v in dims.items()},
        "composite_score": round(composite, 3),
        "passed": passed,
        "reject_reasons": reject_reasons,
        "strategy_id": strategy.get("strategy_id"),
    }


def rank_candidates(
    scorecards: list[dict[str, Any]],
    *,
    min_score: float = 0.55,
) -> list[dict[str, Any]]:
    ok = [s for s in scorecards if s.get("composite_score", 0) >= min_score and not s.get("reject_reasons")]
    rejected = [s for s in scorecards if s not in ok]
    ok.sort(key=lambda x: x.get("composite_score", 0), reverse=True)
    return ok, rejected
