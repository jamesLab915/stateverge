"""Strategy Brain — MAKE/SKIP + edit intent (explainable)."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import repo_root
from stateverge.autonomous.media_probe import classify_content
from stateverge.autonomous.strategy_memory import StrategyMemory


def _queue_score(path: str) -> float | None:
    root = repo_root()
    best = None
    for rel in (
        "data/driving_value/recommended_long_queue.json",
        "data/driving_value/recommended_shorts_queue.json",
        "data/driving_value/recommended_rain_night_queue.json",
    ):
        qp = root / rel
        if not qp.is_file():
            continue
        try:
            items = (json.loads(qp.read_text(encoding="utf-8")).get("items") or [])
        except Exception:
            continue
        name = Path(path).name
        for it in items:
            p = str(it.get("path") or "")
            if p == path or Path(p).name == name:
                sc = float(it.get("score") or 0)
                best = sc if best is None else max(best, sc)
    return best


def decide(
    *,
    asset: dict[str, Any],
    probe_row: dict[str, Any],
    strategy: dict[str, Any],
    rng: random.Random | None = None,
) -> dict[str, Any]:
    """Return decision dict with action MAKE|SKIP and plan fields."""
    rng = rng or random.Random()
    path = str(asset.get("path") or probe_row.get("path") or "")
    dur = float(probe_row.get("duration_sec") or asset.get("duration_sec") or 0)
    content_class = classify_content(probe_row, Path(path))
    qscore = _queue_score(path)
    value = float(qscore if qscore is not None else (asset.get("value_score") or 0) or 60.0)

    min_score = float(strategy.get("min_value_score_long") or 70)
    min_dur = float(strategy.get("min_duration_sec_long") or 900)
    explore = rng.random() < float(strategy.get("exploration_rate") or 0.15)

    reasons: list[str] = []
    action = "MAKE"
    production_type = "long"

    if content_class == "ferry":
        mode = str(strategy.get("default_mode_ferry") or "ferry_real")
    elif dur < 120 and value >= min_score - 5:
        production_type = "shorts"
        mode = str(strategy.get("default_mode_shorts") or "shorts_cinematic")
        reasons.append("short_duration_prefer_shorts")
    else:
        mode = str(strategy.get("default_mode_long") or "driving_music")

    if dur < min_dur and production_type == "long":
        if dur >= 15:
            production_type = "shorts"
            mode = str(strategy.get("default_mode_shorts") or "shorts_cinematic")
            reasons.append("below_long_min_duration_use_shorts")
        else:
            action = "SKIP"
            reasons.append("too_short_for_product")

    if value < min_score and not explore:
        action = "SKIP"
        reasons.append(f"value_score {value:.1f} < min {min_score}")
    elif value < min_score and explore:
        reasons.append("exploration_override_low_score")

    if not probe_row.get("probe_ok"):
        action = "SKIP"
        reasons.append("probe_failed")

    why = "; ".join(reasons) if reasons else "meets_thresholds"
    return {
        "action": action,
        "content_class": content_class,
        "production_type": production_type,
        "renderer": strategy.get("default_renderer") or "davinci_folder_studio",
        "mode": mode,
        "value_score": value,
        "opening_strategy": strategy.get("opening_strategy") or "strong_scene_first",
        "title_family": strategy.get("title_family") or "LOCATION_FIRST",
        "strategy_version": strategy.get("strategy_version"),
        "decision": {
            "why_make_this_video": why,
            "why_these_segments": "full_source_v1 until segment trim in Studio",
            "confidence": float(strategy.get("confidence") or 0.35),
            "exploration": explore,
        },
    }
