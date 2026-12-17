"""Interest scoring for driving segments (explainable)."""

from __future__ import annotations

from typing import Any

HIGHLIGHT_TYPES = {
    "skyline", "bridge", "tunnel", "water", "landmark", "intersection",
    "highway", "night", "rain", "snow",
}


def interest_score(seg: dict[str, Any]) -> dict[str, Any]:
    score = 52.0  # baseline: ordinary driving still usable
    reasons: list[str] = []
    st = str(seg.get("scene_type") or "").lower()
    for ht in HIGHLIGHT_TYPES:
        if ht in st:
            score += 12.0
            reasons.append(f"scene:{ht}")
    if seg.get("landmarks"):
        score += 15.0
        reasons.append("landmark")
    if seg.get("borough") in ("Manhattan", "Brooklyn"):
        score += 3.0  # weak context only — not fame→KEEP
        reasons.append(f"borough_context:{seg.get('borough')}")
    if str(seg.get("day_night") or "") == "night":
        score += 6.0
        reasons.append("night_lights")
    if str(seg.get("weather") or "") in ("rain", "snow"):
        score += 8.0
        reasons.append(seg["weather"])
    vq = float(seg.get("visual_quality") or 50)
    score += (vq - 50) * 0.25
    score = max(0.0, min(100.0, score))
    return {"interest_score": round(score, 2), "interest_reasons": reasons}
