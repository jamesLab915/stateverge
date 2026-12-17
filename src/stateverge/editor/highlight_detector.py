"""Highlight intelligence — extensible landmark / event scoring (not NYC-only hardcode)."""

from __future__ import annotations

import re
from typing import Any

# Extensible catalog: (regex, label, boost)
LANDMARK_CATALOG: list[tuple[re.Pattern[str], str, float]] = [
    (re.compile(r"brooklyn\s*bridge", re.I), "Brooklyn Bridge", 25),
    (re.compile(r"manhattan\s*bridge", re.I), "Manhattan Bridge", 25),
    (re.compile(r"williamsburg\s*bridge", re.I), "Williamsburg Bridge", 22),
    (re.compile(r"queensboro|59th", re.I), "Queensboro Bridge", 22),
    (re.compile(r"holland\s*tunnel", re.I), "Holland Tunnel", 24),
    (re.compile(r"lincoln\s*tunnel", re.I), "Lincoln Tunnel", 24),
    (re.compile(r"times\s*square", re.I), "Times Square", 20),
    (re.compile(r"skyline", re.I), "skyline", 18),
    (re.compile(r"waterfront|east\s*river|hudson", re.I), "waterfront", 15),
    (re.compile(r"manhattan", re.I), "Manhattan", 10),
]

EVENT_BOOSTS = {
    "rain": 12,
    "snow": 14,
    "night": 10,
    "bridge": 18,
    "tunnel": 18,
    "skyline": 16,
    "water": 12,
    "intersection": 8,
    "highway": 6,
}


def score_highlights(seg: dict[str, Any], *, blob: str = "") -> dict[str, Any]:
    score = 0.0
    hits: list[str] = []
    text = " ".join(
        [
            blob,
            str(seg.get("landmarks") or ""),
            str(seg.get("location") or ""),
            str(seg.get("road_name") or ""),
            str(seg.get("route") or ""),
            str(seg.get("scene_type") or ""),
            str(seg.get("ocr_evidence") or ""),
        ]
    )
    for rx, label, boost in LANDMARK_CATALOG:
        if rx.search(text):
            score += boost
            hits.append(label)
    st = str(seg.get("scene_type") or "").lower()
    for k, boost in EVENT_BOOSTS.items():
        if k in st or k == str(seg.get("weather") or "") or k == str(seg.get("day_night") or ""):
            score += boost
            hits.append(k)
    interest = float(seg.get("interest_score") or 0)
    visual = float(seg.get("visual_quality") or 0)
    score += interest * 0.35 + visual * 0.2
    score = max(0.0, min(100.0, score))
    return {
        "highlight_score": round(score, 2),
        "highlight_hits": list(dict.fromkeys(hits)),
        "is_highlight": score >= 65,
    }


def apply_highlight_pass(segments: list[dict[str, Any]], *, path_blob: str = "") -> list[dict[str, Any]]:
    out = []
    for seg in segments:
        h = score_highlights(seg, blob=path_blob)
        s = dict(seg)
        s.update(h)
        if h["is_highlight"] and s.get("decision") == "REMOVE":
            s["decision"] = "SHORTEN"
            s["reasons"] = list(s.get("reasons") or []) + ["highlight_rescue"]
        out.append(s)
    return out
