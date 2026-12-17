"""TIPSY_SCORE and candidate ranking."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from public_domain_music.config import MIN_FULL_SONG_SEC, SCORES_DIR


def compute_tipsy_score(analysis: dict[str, Any], brief: dict[str, Any] | None) -> dict[str, Any]:
    """Weighted tipsy score per spec."""
    mood_fit = 0.72
    if brief:
        style = brief.get("tipsy_style", "")
        if style == "TIPSY_A":
            mood_fit = 0.78
        elif style == "TIPSY_B":
            mood_fit = 0.8
        elif style == "TIPSY_C":
            mood_fit = 0.76

    melodic = float(analysis.get("melodic_coherence") or 0.5)
    arrangement = float(analysis.get("arrangement_coherence") or 0.5)
    vocal = float(analysis.get("vocal_presence") or 0.3)
    if brief and brief.get("no_vocals"):
        vocal = float(analysis.get("melodic_coherence") or 0.6)
    originality = 0.75
    replay = 0.75 if analysis.get("duration_sec", 0) >= MIN_FULL_SONG_SEC else 0.35
    production = 0.65 if analysis.get("playable") else 0.2
    if analysis.get("size_kb", 0) > 1500:
        production += 0.1

    total = (
        mood_fit * 0.25
        + melodic * 0.20
        + arrangement * 0.15
        + vocal * 0.10
        + originality * 0.10
        + replay * 0.10
        + production * 0.10
    )
    return {
        "tipsy_score": round(min(1.0, total), 3),
        "components": {
            "mood_fit": round(mood_fit, 3),
            "melodic_quality": round(melodic, 3),
            "arrangement_coherence": round(arrangement, 3),
            "vocal_quality": round(vocal, 3),
            "originality": round(originality, 3),
            "replayability": round(replay, 3),
            "production_quality": round(production, 3),
        },
        "rights_score": 1.0,
        "playable": analysis.get("playable", False),
    }


def rank_candidates(
    analyses: list[dict[str, Any]],
    briefs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    scored: list[dict[str, Any]] = []
    for a in analyses:
        brief = next((b for b in briefs if b.get("song_id") in a.get("file", "")), None)
        if not brief:
            from public_domain_music.qc.audio_analysis import match_brief_for_file

            brief = match_brief_for_file(Path(a["file"]), briefs)
        score = compute_tipsy_score(a, brief)
        row = {**a, **score, "song_id": brief.get("song_id") if brief else None, "source_track_id": brief.get("source_track_id") if brief else None}
        scored.append(row)
    scored.sort(key=lambda x: x.get("tipsy_score", 0), reverse=True)
    return scored


def select_finals(scored: list[dict[str, Any]], *, per_source: int = 1) -> list[dict[str, Any]]:
    """Pick best playable candidate per source track."""
    finals: list[dict[str, Any]] = []
    seen_sources: set[str] = set()
    for row in scored:
        src = row.get("source_track_id")
        if not src or src in seen_sources:
            continue
        if not row.get("playable"):
            continue
        finals.append(row)
        seen_sources.add(src)
        if len(finals) >= 3:
            break
    return finals


def save_scores(scored: list[dict[str, Any]]) -> Path:
    SCORES_DIR.mkdir(parents=True, exist_ok=True)
    path = SCORES_DIR / "all_candidates.json"
    path.write_text(json.dumps(scored, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
