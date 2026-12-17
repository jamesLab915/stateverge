"""Edit score — explainable weighted components (0–100).

Driving long-form bias: average continuous road should KEEP;
REMOVE only for clear technical/boring failure.
"""

from __future__ import annotations

from typing import Any

from stateverge.editor.config import load_editor_config


def _location_score(seg: dict[str, Any]) -> float:
    """
    Weak editing *context* only — NOT fame→KEEP.
    Known place slightly helps continuity context; UNKNOWN is fine (~45).
    """
    s = 45.0
    conf = float(seg.get("geo_confidence") or 0)
    if conf >= 0.55 and (seg.get("route") or seg.get("road_name") or seg.get("borough")):
        s += 8.0  # context, not destination fame
    # deliberately do NOT add large boost for landmarks / Manhattan
    return max(0.0, min(100.0, s))


def _rarity_score(seg: dict[str, Any], type_counts: dict[str, int]) -> float:
    st = str(seg.get("scene_type") or "street")
    n = type_counts.get(st, 1)
    return max(25.0, min(100.0, 80.0 / max(1, (n ** 0.25))))


def _technical_score(seg: dict[str, Any]) -> float:
    sharp = float(seg.get("sharpness") or 50)
    blur = float(seg.get("blur") or 50)
    shake = float(seg.get("shake") or 25)
    exposure = float(seg.get("exposure") or 50)
    dark = float(seg.get("darkness") or 40)
    tech = 0.35 * sharp + 0.25 * exposure + 0.2 * (100 - blur) + 0.1 * (100 - shake) + 0.1 * (100 - dark * 0.5)
    return max(0.0, min(100.0, tech))


def score_segment(
    seg: dict[str, Any],
    *,
    type_counts: dict[str, int] | None = None,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = cfg or load_editor_config()
    w = cfg.get("weights") or {}
    th = cfg.get("thresholds") or {}

    technical = _technical_score(seg)
    visual = float(seg.get("visual_quality") or 55)
    interest = float(seg.get("interest_score") or 50)
    continuity = float(seg.get("continuity_score") or 55)
    location = _location_score(seg)
    rarity = _rarity_score(seg, type_counts or {})
    motion = float(seg.get("motion_score") or 55)
    stationary = float(seg.get("stationary_probability") or 20)
    dup = float(seg.get("duplicate_similarity") or 0)

    # Consecutive similar driving is normal — only penalize extreme clones
    rep_pen = min(25.0, (dup - 92) * 2.0) if dup >= 92 else 0.0
    stat_pen = max(0.0, (stationary - 65) * 1.2) if stationary > 65 else 0.0

    # Weighted average of positives (weights treated as relative importance)
    pos_keys = {
        "technical": technical,
        "visual": visual,
        "interest": interest,
        "continuity": continuity,
        "location": location,
        "rarity": rarity,
        "motion": motion,
    }
    pos_w = {k: float(w.get(k, 0.1)) for k in pos_keys}
    wsum = sum(pos_w.values()) or 1.0
    base = sum(pos_w[k] * pos_keys[k] for k in pos_keys) / wsum
    edit_score = base
    edit_score -= float(w.get("repetition_penalty", 0.08)) * rep_pen * 2.5
    edit_score -= float(w.get("stationary_penalty", 0.10)) * stat_pen * 2.5
    # Mild journey prior: street/city/highway continuous footage starts slightly above KEEP
    st = str(seg.get("scene_type") or "street")
    if st in ("street", "city", "highway", "road", "suburb") and stationary < 55:
        edit_score += 6.0

    # GEO_STORY_VALUE is narrative context — small influence only (not fame→KEEP)
    gsv = float(seg.get("geo_story_value") or 0)
    edit_score += gsv * 4.0  # at most +4 points

    # Severe technical failure must still be removable even at famous places
    severe = (
        float(seg.get("blur") or 0) >= 85
        or float(seg.get("shake") or 0) >= 80
        or float(seg.get("exposure") or 50) <= 12
        or float(seg.get("darkness") or 0) >= 92
    )
    edit_score = max(0.0, min(100.0, edit_score))

    keep_min = float(th.get("keep_min", 52))
    shorten_min = float(th.get("shorten_min", 32))

    if severe:
        decision = "REMOVE"
    elif seg.get("keep_for_continuity") or seg.get("continuity_protected"):
        # narrative protection applied in later pass; here soft-hold only if already flagged
        decision = "PROTECTED" if float(seg.get("geo_story_value") or 0) >= 0.7 else (
            "KEEP" if edit_score >= shorten_min else "SHORTEN"
        )
    elif edit_score >= keep_min:
        decision = "KEEP"
    elif edit_score >= shorten_min:
        decision = "SHORTEN"
    else:
        decision = "REMOVE"

    reasons: list[str] = []
    if severe:
        reasons.append("severe_technical_failure")
    if interest >= 70:
        reasons.append("high interest")
    if visual >= 70:
        reasons.append("high visual quality")
    if continuity >= 70:
        reasons.append("route continuity")
    # Do NOT reason "Manhattan → keep"
    if gsv >= 0.7:
        reasons.append(f"geo_story_value={gsv:.2f} ({seg.get('geo_story_reason') or 'narrative'})")
    if decision == "KEEP" and not reasons:
        reasons.append("journey route keep")
    if decision == "REMOVE":
        reasons.append(f"low edit_score={edit_score:.0f}" if not severe else "unusable_footage")
    if decision == "SHORTEN":
        reasons.append("compress low-value stretch")

    return {
        "technical_score": round(technical, 2),
        "visual_score": round(visual, 2),
        "interest_score": round(interest, 2),
        "continuity_score": round(continuity, 2),
        "location_score": round(location, 2),
        "geo_story_value": round(gsv, 3),
        "rarity_score": round(rarity, 2),
        "motion_score": round(motion, 2),
        "repetition_penalty": round(rep_pen, 2),
        "stationary_penalty": round(stat_pen, 2),
        "edit_score": round(edit_score, 2),
        "decision": decision,
        "reasons": reasons,
        "score_components": {
            "technical": round(technical, 2),
            "visual": round(visual, 2),
            "interest": round(interest, 2),
            "continuity": round(continuity, 2),
            "location_context": round(location, 2),
            "geo_story_value": round(gsv, 3),
            "rarity": round(rarity, 2),
            "motion": round(motion, 2),
            "repetition_penalty": round(rep_pen, 2),
            "stationary_penalty": round(stat_pen, 2),
        },
    }


def enforce_journey_floor(
    segments: list[dict[str, Any]],
    *,
    original_duration: float,
    min_keep_ratio: float = 0.45,
) -> list[dict[str, Any]]:
    """Ensure long-form keeps enough journey duration (promote best REMOVEs)."""
    if original_duration <= 0:
        return segments
    out = [dict(s) for s in segments]

    def keep_dur() -> float:
        return sum(
            float(s.get("shorten_to_sec") or s["duration"])
            for s in out
            if s.get("decision") in ("KEEP", "SHORTEN", "PROTECTED")
        )

    target = original_duration * min_keep_ratio
    if keep_dur() >= target:
        return out

    # Promote REMOVE → SHORTEN → KEEP by edit_score
    removed = sorted(
        [s for s in out if s.get("decision") == "REMOVE"],
        key=lambda x: float(x.get("edit_score") or 0),
        reverse=True,
    )
    for s in removed:
        if keep_dur() >= target:
            break
        for row in out:
            if row["segment_id"] == s["segment_id"]:
                row["decision"] = "KEEP"
                row["reasons"] = list(row.get("reasons") or []) + ["journey_floor_promote"]
                break
    return out
