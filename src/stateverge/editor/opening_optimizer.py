"""Opening optimizer — top cold-open candidates (5–12s), clean cinematic."""

from __future__ import annotations

from typing import Any

from stateverge.editor.config import load_editor_config


def opening_candidates(
    segments: list[dict[str, Any]],
    *,
    cfg: dict[str, Any] | None = None,
    top_n: int = 5,
) -> list[dict[str, Any]]:
    cfg = cfg or load_editor_config()
    th = cfg.get("thresholds") or {}
    lo = float(th.get("cold_open_sec_min", 5))
    hi = float(th.get("cold_open_sec_max", 12))
    opening_min = float(th.get("opening_min", 70))

    cands: list[dict[str, Any]] = []
    for seg in segments:
        # Prefer mid/late journey teaser — not the first 15% of the drive
        total_hint = max((float(s.get("end_time") or 0) for s in segments), default=0)
        min_t = max(15.0, total_hint * 0.15)
        if float(seg.get("start_time") or 0) < min_t:
            continue
        visual = float(seg.get("visual_quality") or 0)
        shake = float(seg.get("shake") or 0)
        dark = float(seg.get("darkness") or 0)
        if dark >= 85 or shake >= 75 or visual < 35:
            continue
        interest = float(seg.get("interest_score") or 0)
        highlight = float(seg.get("highlight_score") or interest)
        motion = float(seg.get("motion_score") or 50)
        score = 0.35 * highlight + 0.25 * visual + 0.25 * interest + 0.15 * motion
        # Always consider top relative candidates even if under absolute min
        if score < opening_min * 0.7:
            continue
        dur = min(hi, max(lo, float(seg.get("duration") or lo)))
        # Prefer a window inside the segment
        start = float(seg["start_time"])
        end = min(float(seg["end_time"]), start + dur)
        if end - start < lo:
            continue
        reasons = []
        if seg.get("highlight_hits"):
            reasons.extend(list(seg["highlight_hits"])[:3])
        if visual >= 70:
            reasons.append("strong visual")
        if motion >= 60:
            reasons.append("motion present")
        if seg.get("borough"):
            reasons.append(str(seg["borough"]))
        cands.append(
            {
                "segment_id": seg["segment_id"],
                "timestamp": round(start, 3),
                "start_time": round(start, 3),
                "end_time": round(end, 3),
                "duration": round(end - start, 3),
                "score": round(score, 2),
                "reason": ", ".join(reasons) or f"score={score:.0f}",
            }
        )

    cands.sort(key=lambda x: x["score"], reverse=True)
    # dedupe nearby timestamps
    picked: list[dict[str, Any]] = []
    for c in cands:
        if any(abs(c["timestamp"] - p["timestamp"]) < 20 for p in picked):
            continue
        picked.append(c)
        if len(picked) >= top_n:
            break
    return picked


def select_cold_open(candidates: list[dict[str, Any]]) -> dict[str, Any] | None:
    return candidates[0] if candidates else None
