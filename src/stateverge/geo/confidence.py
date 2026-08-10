"""Unified geo confidence bands."""

from __future__ import annotations

from typing import Any


def band(confidence: float) -> str:
    c = float(confidence)
    if c >= 0.85:
        return "CONFIRMED"
    if c >= 0.65:
        return "LIKELY"
    if c >= 0.45:
        return "UNCERTAIN"
    return "UNKNOWN"


def clamp(c: float) -> float:
    return max(0.0, min(1.0, float(c)))


def may_emit_as_fact(confidence: float) -> bool:
    """Only CONFIRMED/LIKELY may appear as primary location facts."""
    return float(confidence) >= 0.65


def summarize_confidence(parts: list[dict[str, Any]]) -> float:
    if not parts:
        return 0.0
    # continuity-aware: weight by confidence, penalize sparse evidence
    vals = [clamp(float(p.get("confidence") or 0)) for p in parts]
    return clamp(sum(vals) / len(vals))
