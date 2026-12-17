"""Professional Driving Cut Rhythm Guard — temporal smoothing for long-form.

Driving long videos are not Shorts. Prefer long continuous KEEP runs.
"""

from __future__ import annotations

from typing import Any


ACTIVE = frozenset({"KEEP", "SHORTEN", "PROTECTED"})
INACTIVE = frozenset({"REMOVE"})


def _is_active(d: str | None) -> bool:
    return str(d or "KEEP") in ACTIVE


def apply_cut_rhythm_guard(
    segments: list[dict[str, Any]],
    *,
    min_keep_run: int = 4,
    min_remove_run: int = 2,
    cut_hysteresis: float = 6.0,
    neighbor_smoothing: bool = True,
) -> list[dict[str, Any]]:
    """
    Temporal smoothing:
    - MIN_KEEP_RUN: isolated REMOVEs inside KEEP runs are absorbed
    - MIN_REMOVE_RUN: isolated KEEPs inside REMOVE runs are demoted unless PROTECTED
    - CUT_HYSTERESIS: small score wobble near threshold does not flip decision
    - NEIGHBOR_SMOOTHING: majority vote with neighbors for non-protected segs
    """
    if not segments:
        return segments
    out = [dict(s) for s in segments]

    # 1) Hysteresis: absorb score-noise flips only (not intentional rhythm removes)
    for i, s in enumerate(out):
        if s.get("decision") == "PROTECTED":
            continue
        score = float(s.get("edit_score") or 0)
        reasons = set(s.get("reasons") or [])
        intentional_remove = bool(reasons & {"rhythm_remove_filler", "pace_remove", "boring_action"})
        prev = out[i - 1] if i else None
        if (
            prev
            and _is_active(prev.get("decision"))
            and s.get("decision") == "REMOVE"
            and not intentional_remove
        ):
            if score >= (52.0 - cut_hysteresis):
                s["decision"] = "SHORTEN"
                s["reasons"] = list(s.get("reasons") or []) + ["cut_hysteresis"]
        if (
            prev
            and prev.get("decision") == "REMOVE"
            and s.get("decision") == "KEEP"
            and not s.get("is_highlight")
        ):
            if score <= (52.0 + cut_hysteresis):
                s["decision"] = "SHORTEN"
                s["reasons"] = list(s.get("reasons") or []) + ["cut_hysteresis_enter"]

    # 2) Neighbor majority smoothing (non-protected)
    if neighbor_smoothing and len(out) >= 3:
        snap = [s.get("decision") for s in out]
        for i in range(1, len(out) - 1):
            if out[i].get("decision") == "PROTECTED" or out[i].get("continuity_protected"):
                continue
            if out[i].get("is_highlight"):
                continue
            left, right = snap[i - 1], snap[i + 1]
            cur = snap[i]
            # Isolated REMOVE between pure KEEPs → SHORTEN (not hard cut)
            if cur == "REMOVE" and left == "KEEP" and right == "KEEP":
                out[i]["decision"] = "SHORTEN"
                out[i]["reasons"] = list(out[i].get("reasons") or []) + ["neighbor_smooth_absorb_remove"]
            # Isolated KEEP between REMOVEs → REMOVE (unless highlight/protected)
            if cur == "KEEP" and left == "REMOVE" and right == "REMOVE":
                out[i]["decision"] = "REMOVE"
                out[i]["reasons"] = list(out[i].get("reasons") or []) + ["neighbor_smooth_absorb_keep"]

    # 3) Enforce MIN_KEEP_RUN / MIN_REMOVE_RUN on runs
    def _runs() -> list[tuple[int, int, str]]:
        runs = []
        i = 0
        while i < len(out):
            d = "ACTIVE" if _is_active(out[i].get("decision")) else "INACTIVE"
            j = i + 1
            while j < len(out):
                dj = "ACTIVE" if _is_active(out[j].get("decision")) else "INACTIVE"
                if dj != d:
                    break
                j += 1
            runs.append((i, j, d))
            i = j
        return runs

    for start, end, kind in _runs():
        length = end - start
        if kind == "INACTIVE" and length < min_remove_run:
            # Too short remove island → convert to SHORTEN
            for k in range(start, end):
                if out[k].get("decision") == "PROTECTED":
                    continue
                out[k]["decision"] = "SHORTEN"
                out[k]["shorten_to_sec"] = min(float(out[k].get("duration") or 5), 3.0)
                out[k]["reasons"] = list(out[k].get("reasons") or []) + ["min_remove_run"]
        if kind == "ACTIVE" and length < min_keep_run:
            # Short active island inside larger removes: if neighbors inactive, allow;
            # if sandwiched briefly, merge toward neighbors unless protected/highlight
            left_inactive = start > 0 and not _is_active(out[start - 1].get("decision"))
            right_inactive = end < len(out) and not _is_active(out[end].get("decision") if end < len(out) else None)
            if left_inactive and right_inactive:
                for k in range(start, end):
                    if out[k].get("decision") == "PROTECTED" or out[k].get("is_highlight"):
                        continue
                    out[k]["decision"] = "REMOVE"
                    out[k]["reasons"] = list(out[k].get("reasons") or []) + ["min_keep_run_merge"]

    # 4) Merge micro SHORTEN flickers: SHORTEN alone between KEEP → KEEP
    for i in range(1, len(out) - 1):
        if out[i].get("decision") != "SHORTEN":
            continue
        if out[i - 1].get("decision") == "KEEP" and out[i + 1].get("decision") == "KEEP":
            if float(out[i].get("edit_score") or 0) >= 40:
                out[i]["decision"] = "KEEP"
                out[i]["reasons"] = list(out[i].get("reasons") or []) + ["micro_shorten_absorb"]

    # 5) Annotate cut stats
    cut_count = 0
    for i in range(1, len(out)):
        a = _is_active(out[i - 1].get("decision"))
        b = _is_active(out[i].get("decision"))
        if a != b:
            cut_count += 1
    if out:
        out[0]["_rhythm_meta"] = {
            "cut_count": cut_count,
            "min_keep_run": min_keep_run,
            "min_remove_run": min_remove_run,
            "cut_hysteresis": cut_hysteresis,
        }
    return out


def detect_over_editing(segments: list[dict[str, Any]]) -> dict[str, Any]:
    """Flag Shorts-like fragmentation based on merged KEEP runs, not DNA window size."""
    if not segments:
        return {"over_editing": False, "flags": []}
    flags = []

    # Merge consecutive active segments into runs
    runs: list[float] = []
    cur = 0.0
    prev_active = False
    for s in segments:
        active = _is_active(s.get("decision"))
        dur = float(s.get("shorten_to_sec") or s.get("duration") or 0) if s.get("decision") == "SHORTEN" else float(s.get("duration") or 0)
        if not active:
            dur = 0.0
        if active:
            if prev_active:
                cur += dur
            else:
                if cur > 0:
                    runs.append(cur)
                cur = dur
            prev_active = True
        else:
            if prev_active and cur > 0:
                runs.append(cur)
            cur = 0.0
            prev_active = False
    if prev_active and cur > 0:
        runs.append(cur)

    short_runs = sum(1 for d in runs if d < 8.0)
    if runs and short_runs / len(runs) >= 0.55 and len(runs) >= 6:
        flags.append("too_many_sub_8s_keep_runs")

    cuts = 0
    consecutive_micro = 0
    max_consec_micro = 0
    for i in range(1, len(segments)):
        if _is_active(segments[i - 1].get("decision")) != _is_active(segments[i].get("decision")):
            cuts += 1
            left_d = float(segments[i - 1].get("duration") or 0)
            right_d = float(segments[i].get("duration") or 0)
            if left_d <= 6 and right_d <= 6:
                consecutive_micro += 1
                max_consec_micro = max(max_consec_micro, consecutive_micro)
            else:
                consecutive_micro = 0
    total_dur = sum(float(s.get("duration") or 0) for s in segments) or 1.0
    cuts_per_min = cuts / (total_dur / 60.0)
    if cuts_per_min > 8:
        flags.append(f"high_cut_density:{cuts_per_min:.1f}/min")
    if max_consec_micro >= 3:
        flags.append(f"consecutive_micro_cuts:{max_consec_micro}")

    for s in segments:
        st = str(s.get("scene_type") or "").lower()
        if s.get("decision") == "REMOVE" and st in ("bridge", "tunnel"):
            flags.append(f"critical_remove:{s.get('segment_id')}:{st}")
        if s.get("decision") == "REMOVE" and s.get("continuity_protected"):
            flags.append(f"protected_removed:{s.get('segment_id')}")

    return {
        "over_editing": bool(flags),
        "flags": flags[:40],
        "cuts": cuts,
        "cuts_per_min": round(cuts_per_min, 2),
        "keep_run_count": len(runs),
        "median_keep_run_sec": round(sorted(runs)[len(runs) // 2], 2) if runs else 0.0,
        "short_keep_run_ratio": round(short_runs / max(1, len(runs)), 3),
        "consecutive_micro_cuts": max_consec_micro,
    }
