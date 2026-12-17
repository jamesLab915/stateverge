"""MICRO_GAP_REPAIR — absorb meaningless single-segment flip cuts."""

from __future__ import annotations

from typing import Any

ACTIVE = frozenset({"KEEP", "SHORTEN", "PROTECTED"})
INTENTIONAL_REMOVE = frozenset(
    {
        "boring_action",
        "rhythm_remove_filler",
        "pace_remove",
        "severe_technical",
        "stationary_action",
        "blur_fail",
        "shake_fail",
        "duplicate_repetitive",
        "parking_lot",
        "low_visual",
    }
)


def _active(d: str | None) -> bool:
    return str(d or "KEEP") in ACTIVE


def _same_road_scene(a: dict[str, Any], b: dict[str, Any]) -> bool:
    for key in ("route", "road_name", "direction", "scene_type", "borough"):
        va, vb = a.get(key), b.get(key)
        if va and vb and va != vb:
            return False
    return True


def _intentional_remove(s: dict[str, Any]) -> bool:
    reasons = set(s.get("reasons") or [])
    if reasons & INTENTIONAL_REMOVE:
        return True
    if float(s.get("stationary_probability") or 0) >= 70:
        return True
    if float(s.get("blur") or 0) >= 80 or float(s.get("shake") or 0) >= 75:
        return True
    if float(s.get("edit_score") or 0) < 35:
        return True
    return False


def repair_micro_gaps(segments: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Only repair true micro flip-cuts:
      KEEP · REMOVE(1× mild) · KEEP  → KEEP
    Do not erase intentional boring/technical removes or multi-segment remove runs.
    """
    out = [dict(s) for s in segments]
    repaired = 0
    details: list[dict[str, Any]] = []

    # Pass 1: isolated single REMOVE between actives (mild + same context)
    i = 1
    while i < len(out) - 1:
        if out[i].get("decision") != "REMOVE":
            i += 1
            continue
        # island length
        j = i
        while j < len(out) and out[j].get("decision") == "REMOVE":
            j += 1
        length = j - i
        if length != 1:
            i = j
            continue
        if not (_active(out[i - 1].get("decision")) and j < len(out) and _active(out[j].get("decision"))):
            i = j
            continue
        island = out[i]
        if _intentional_remove(island):
            i = j
            continue
        left, right = out[i - 1], out[j]
        mild = float(island.get("edit_score") or 0) >= 45
        same = _same_road_scene(left, right) and _same_road_scene(left, island)
        if mild and same:
            out[i]["decision"] = "KEEP"
            out[i]["reasons"] = list(out[i].get("reasons") or []) + ["micro_gap_repair"]
            repaired += 1
            details.append({"type": "absorb_remove_island", "start": out[i]["start_time"], "n": 1})
        i = j

    # Pass 2: isolated KEEP island (1 seg) between REMOVEs — unless continuity/highlight
    for i in range(1, len(out) - 1):
        if out[i].get("decision") != "KEEP":
            continue
        if out[i].get("keep_for_continuity") or out[i].get("is_highlight") or out[i].get("decision") == "PROTECTED":
            continue
        if out[i - 1].get("decision") == "REMOVE" and out[i + 1].get("decision") == "REMOVE":
            if float(out[i].get("edit_score") or 0) < 70 and float(out[i].get("geo_story_value") or 0) < 0.7:
                out[i]["decision"] = "REMOVE"
                out[i]["reasons"] = list(out[i].get("reasons") or []) + ["micro_keep_island_absorb"]
                repaired += 1
                details.append({"type": "absorb_keep_island", "start": out[i]["start_time"], "n": 1})

    return out, {"micro_gaps_repaired": repaired, "details": details[:50]}
