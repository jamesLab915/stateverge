"""PLAN → SELECT → ASSEMBLE. Reuses editor V2 ideas without copying CutClaw."""

from __future__ import annotations

from typing import Any

from driving_intelligence.editor.continuity_planner import score_continuity
from driving_intelligence.editor.shot_selector import select_shots


def plan_edit(
    *,
    scenes: list[dict[str, Any]],
    story: dict[str, Any],
    cfg: dict[str, Any],
    source_path: str,
    video_id: str,
) -> dict[str, Any]:
    shots = select_shots(
        scenes,
        min_shot=float(cfg.get("min_shot_sec") or 20),
        median_min=float(cfg.get("median_shot_target_min") or 30),
        median_max=float(cfg.get("median_shot_target_max") or 120),
    )
    cont = score_continuity(shots, story)
    durs = [float(s["duration"]) for s in shots]
    durs_sorted = sorted(durs)
    median = durs_sorted[len(durs_sorted) // 2] if durs_sorted else 0.0
    return {
        "schema": "EDIT_PLAN_v3",
        "loop": ["PLAN", "SELECT", "ASSEMBLE", "REVIEW", "REVISE"],
        "video_id": video_id,
        "source_path": source_path,
        "style": story.get("style") or "DRIVE_ONLY",
        "shots": shots,
        "n_edits": max(0, len(shots) - 1),
        "n_shots": len(shots),
        "median_shot_sec": round(median, 2),
        "total_sec": round(sum(durs), 2),
        "continuity": cont,
        "story_phases": story.get("phases") or [],
        "rules": {
            "long_natural_shots": True,
            "route_continuity_first": True,
            "micro_cut_avoidance": True,
            "no_random_montage": True,
            "median_shot_target": [30, 120],
        },
    }
