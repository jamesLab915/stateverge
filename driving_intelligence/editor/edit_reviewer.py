"""REVIEW → REVISE (CutClaw-inspired, heuristic critic — no MLLM required)."""

from __future__ import annotations

from typing import Any

from driving_intelligence.editor.shot_selector import select_shots


def review_and_revise(edit_plan: dict[str, Any], scenes: list[dict[str, Any]], cfg: dict[str, Any]) -> dict[str, Any]:
    flags: list[str] = []
    shots = list(edit_plan.get("shots") or [])
    micro = [s for s in shots if float(s.get("duration") or 0) < 8]
    if micro:
        flags.append(f"micro_clips:{len(micro)}")
        shots = [s for s in shots if float(s.get("duration") or 0) >= 8]
    if edit_plan.get("continuity", {}).get("pingpong"):
        flags.append("route_jump_pingpong")
    gaps = 0
    for a, b in zip(shots, shots[1:]):
        if float(b["start_time"]) - float(a["end_time"]) > 2.5:
            gaps += 1
    if gaps:
        flags.append(f"micro_gaps:{gaps}")
    revised = dict(edit_plan)
    revised["shots"] = shots
    revised["n_shots"] = len(shots)
    revised["n_edits"] = max(0, len(shots) - 1)
    durs = sorted(float(s["duration"]) for s in shots)
    revised["median_shot_sec"] = round(durs[len(durs) // 2], 2) if durs else 0
    revised["total_sec"] = round(sum(float(s["duration"]) for s in shots), 2)
    revised["review"] = {
        "flags": flags,
        "revised": bool(flags),
        "status": "PASS" if not flags else "REVISED",
    }
    return revised
