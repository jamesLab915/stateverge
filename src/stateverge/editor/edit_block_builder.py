"""EDIT_BLOCK builder — 5s segments are analysis units, not final cut units."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ACTIVE = frozenset({"KEEP", "SHORTEN", "PROTECTED"})


def _is_active(d: str | None) -> bool:
    return str(d or "KEEP") in ACTIVE


def _same_context(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """Soft sameness for merging into one professional shot."""
    if a.get("story_phase") and b.get("story_phase") and a.get("story_phase") != b.get("story_phase"):
        # allow TRAVEL↔TRAVEL only mismatch soft; hard break on TRANSITION/HIGHLIGHT boundaries handled by events
        if {a.get("story_phase"), b.get("story_phase")} & {"TRANSITION", "HIGHLIGHT", "APPROACH", "DEPARTURE"}:
            if a.get("story_phase") != b.get("story_phase"):
                return False
    for key in ("route", "road_name", "direction", "borough"):
        va, vb = a.get(key), b.get(key)
        if va and vb and va != vb:
            return False
    la = str(a.get("route_location_label") or a.get("location") or "UNKNOWN")
    lb = str(b.get("route_location_label") or b.get("location") or "UNKNOWN")
    if la != "UNKNOWN" and lb != "UNKNOWN" and la != lb:
        return False
    # scene type soft
    sa, sb = str(a.get("scene_type") or ""), str(b.get("scene_type") or "")
    if sa and sb and sa != sb and {sa, sb} & {"bridge", "tunnel"}:
        return False
    return True


def _majority_action(segs: list[dict[str, Any]]) -> str:
    if any(s.get("keep_for_continuity") or s.get("decision") == "PROTECTED" for s in segs):
        # protected narrative → KEEP block unless all severe remove
        if all(s.get("decision") == "REMOVE" and "severe_technical" in " ".join(s.get("reasons") or []) for s in segs):
            return "REMOVE"
        return "KEEP"
    weights = {"KEEP": 0, "SHORTEN": 0, "REMOVE": 0, "PROTECTED": 0}
    for s in segs:
        d = str(s.get("decision") or "KEEP")
        weights[d] = weights.get(d, 0) + float(s.get("duration") or 0)
    # PROTECTED counts as KEEP for block action
    weights["KEEP"] += weights.get("PROTECTED", 0)
    best = max(("KEEP", "SHORTEN", "REMOVE"), key=lambda k: weights.get(k, 0))
    return best


def _action_bucket(d: str | None) -> str:
    """KEEP/PROTECTED share a shot; SHORTEN and REMOVE stay separate cut units."""
    x = str(d or "KEEP")
    if x in ("KEEP", "PROTECTED"):
        return "KEEP"
    if x == "SHORTEN":
        return "SHORTEN"
    return "REMOVE"


def build_edit_blocks(
    segments: list[dict[str, Any]],
    *,
    events: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """
    Aggregate consecutive analysis segments into EDIT_BLOCKs.
    Split on hard context breaks or KEEP / SHORTEN / REMOVE polarity changes.
    """
    if not segments:
        return []
    segs = [dict(s) for s in segments]
    blocks: list[list[dict[str, Any]]] = []
    cur = [segs[0]]
    for s in segs[1:]:
        prev = cur[-1]
        same = _same_context(prev, s)
        if same and _action_bucket(prev.get("decision")) == _action_bucket(s.get("decision")):
            cur.append(s)
            continue
        blocks.append(cur)
        cur = [s]
    blocks.append(cur)

    out: list[dict[str, Any]] = []
    for i, group in enumerate(blocks):
        scores = [float(s.get("edit_score") or 0) for s in group]
        start = float(group[0]["start_time"])
        end = float(group[-1]["end_time"])
        action = _majority_action(group)
        # Force bucket if unanimous polarity
        buckets = {_action_bucket(s.get("decision")) for s in group}
        if len(buckets) == 1:
            action = next(iter(buckets))
            if action == "KEEP" and any(s.get("decision") == "PROTECTED" for s in group):
                pass  # still KEEP for block action; continuity flagged below
        shorten_to = None
        if action == "SHORTEN":
            shorten_to = max(8.0, (end - start) * 0.55)

        loc = group[0].get("route_location_label") or group[0].get("location") or "UNKNOWN"
        road = group[0].get("road_name") or group[0].get("route")
        story = group[0].get("story_phase") or "TRAVEL"

        vis = [float(s.get("visual_quality") or s.get("visual_score") or 50) for s in group]
        mot = [float(s.get("motion_score") or 50) for s in group]
        vis_cons = max(0.0, 1.0 - (max(vis) - min(vis)) / 100.0) if vis else 0.5
        mot_cons = max(0.0, 1.0 - (max(mot) - min(mot)) / 100.0) if mot else 0.5
        route_cont = 1.0 if all(_same_context(group[0], g) for g in group[1:]) else 0.6

        near_ev = []
        for e in events or []:
            if start - 5 <= float(e.get("timestamp") or 0) <= end + 5:
                near_ev.append(e.get("event_type"))

        out.append(
            {
                "block_id": f"b{i:04d}",
                "start": round(start, 3),
                "end": round(end, 3),
                "duration": round(end - start, 3),
                "segments": [s.get("segment_id") for s in group],
                "segment_count": len(group),
                "location": loc,
                "road": road,
                "direction": group[0].get("direction"),
                "story_role": story,
                "average_edit_score": round(sum(scores) / max(1, len(scores)), 2),
                "minimum_edit_score": round(min(scores) if scores else 0, 2),
                "maximum_edit_score": round(max(scores) if scores else 0, 2),
                "visual_consistency": round(vis_cons, 3),
                "motion_consistency": round(mot_cons, 3),
                "route_continuity": round(route_cont, 3),
                "recommended_action": action,
                "shorten_to_sec": round(shorten_to, 2) if shorten_to else None,
                "keep_for_continuity": any(s.get("keep_for_continuity") for s in group),
                "geo_story_value_max": round(max(float(s.get("geo_story_value") or 0) for s in group), 3),
                "nearby_route_events": near_ev[:6],
                "cut_risk": None,
            }
        )
    return out


def repair_micro_gaps_on_blocks(blocks: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Absorb tiny REMOVE/SHORTEN islands between KEEP blocks (same road/story)."""
    out = [dict(b) for b in blocks]
    repaired = 0
    i = 1
    while i < len(out) - 1:
        cur = out[i]
        left, right = out[i - 1], out[i + 1]
        dur = float(cur.get("duration") or 0)
        # Prefer absorbing short islands that create meaningless jump cuts
        if (
            left.get("recommended_action") == "KEEP"
            and right.get("recommended_action") == "KEEP"
            and cur.get("recommended_action") in ("REMOVE", "SHORTEN")
            and dur <= 15
            and float(cur.get("minimum_edit_score") or 0) >= 38
            and not cur.get("event_window_protected")
            and float(left.get("duration") or 0) >= 10
            and float(right.get("duration") or 0) >= 10
            and (left.get("road") == right.get("road") or not left.get("road") or not right.get("road"))
        ):
            out[i]["recommended_action"] = "KEEP"
            out[i]["reasons"] = list(out[i].get("reasons") or []) + ["block_micro_gap_repair"]
            repaired += 1
        # Also absorb KEEP islands shorter than 8s between REMOVEs (unless continuity)
        if (
            left.get("recommended_action") == "REMOVE"
            and right.get("recommended_action") == "REMOVE"
            and cur.get("recommended_action") == "KEEP"
            and dur < 8
            and not cur.get("keep_for_continuity")
            and not cur.get("event_window_protected")
            and float(cur.get("geo_story_value_max") or 0) < 0.65
        ):
            out[i]["recommended_action"] = "REMOVE"
            out[i]["reasons"] = list(out[i].get("reasons") or []) + ["block_keep_island_absorb"]
            repaired += 1
        i += 1
    return out, repaired


def promote_shorten_bridges(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """When SHORTEN sits between two KEEP with same story, prefer KEEP (no micro compress cut)."""
    out = [dict(b) for b in blocks]
    for i in range(1, len(out) - 1):
        if out[i].get("recommended_action") != "SHORTEN":
            continue
        left, right = out[i - 1], out[i + 1]
        if left.get("recommended_action") == "KEEP" and right.get("recommended_action") == "KEEP":
            if float(out[i].get("duration") or 0) <= 20 and float(out[i].get("average_edit_score") or 0) >= 50:
                out[i]["recommended_action"] = "KEEP"
                out[i]["shorten_to_sec"] = None
                out[i]["reasons"] = list(out[i].get("reasons") or []) + ["shorten_bridge_to_keep"]
    return out


def professionalize_edit_blocks(
    blocks: list[dict[str, Any]],
    *,
    min_meaningful_remove_sec: float = 25.0,
    target_keep_ratio: float = 0.65,
    min_keep_shot_sec: float = 25.0,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Collapse rhythm chatter into professional shots:
    - SHORTEN treated as continuous KEEP (compress preference dropped for mild chatter)
    - Mild short REMOVE islands absorbed into surrounding KEEP
    - Long KEEP blocks may receive sparse intentional REMOVE windows to hit keep ratio
    """
    meta = {"shorten_promoted": 0, "mild_removes_absorbed": 0, "pacing_removes": 0}
    out = [dict(b) for b in blocks]

    # 1) Promote mild SHORTEN → KEEP (avoid micro compress cuts in continuous driving)
    for b in out:
        if b.get("recommended_action") == "SHORTEN" and float(b.get("average_edit_score") or 0) >= 52:
            b["recommended_action"] = "KEEP"
            b["shorten_to_sec"] = None
            b["reasons"] = list(b.get("reasons") or []) + ["pro_shorten_to_keep"]
            meta["shorten_promoted"] += 1

    out = coalesce_same_action_blocks(out)

    # 2) Absorb mild REMOVE shorter than meaningful threshold between KEEP (or any REMOVE island)
    changed = True
    while changed:
        changed = False
        i = 0
        while i < len(out):
            b = out[i]
            if b.get("recommended_action") != "REMOVE":
                i += 1
                continue
            dur = float(b.get("duration") or 0)
            mild = float(b.get("minimum_edit_score") or 0) >= 48
            if dur < min_meaningful_remove_sec and mild and not b.get("event_window_protected"):
                b["recommended_action"] = "KEEP"
                b["reasons"] = list(b.get("reasons") or []) + ["pro_absorb_short_remove"]
                meta["mild_removes_absorbed"] += 1
                changed = True
            i += 1
        if changed:
            out = coalesce_same_action_blocks(out)

    # 3) Drop tiny KEEP islands (< min_keep_shot) between REMOVEs
    for i in range(1, len(out) - 1):
        if (
            out[i].get("recommended_action") == "KEEP"
            and float(out[i].get("duration") or 0) < min_keep_shot_sec
            and out[i - 1].get("recommended_action") == "REMOVE"
            and out[i + 1].get("recommended_action") == "REMOVE"
            and not out[i].get("keep_for_continuity")
            and not out[i].get("event_window_protected")
        ):
            out[i]["recommended_action"] = "REMOVE"
            out[i]["reasons"] = list(out[i].get("reasons") or []) + ["pro_absorb_short_keep"]
            meta["mild_removes_absorbed"] += 1
    out = coalesce_same_action_blocks(out)

    # 4) Sparse pacing: repeatedly carve REMOVE windows until near target keep ratio
    total = sum(float(b.get("duration") or 0) for b in out) or 1.0
    target_keep_ratio = float(target_keep_ratio)
    for _ in range(20):
        keep = sum(float(b.get("duration") or 0) for b in out if b.get("recommended_action") == "KEEP")
        if keep / total <= target_keep_ratio + 0.02:
            break
        candidates = [
            (i, b)
            for i, b in enumerate(out)
            if b.get("recommended_action") == "KEEP"
            and float(b.get("duration") or 0) >= 80
            and (not b.get("event_window_protected") or float(b.get("duration") or 0) >= 120)
        ]
        if not candidates:
            break
        candidates.sort(key=lambda x: float(x[1].get("duration") or 0), reverse=True)
        i, b = candidates[0]
        if b.get("event_window_protected") and float(b.get("duration") or 0) < 120:
            break
        dur = float(b["duration"])
        rem = max(min_meaningful_remove_sec, min(dur * 0.20, 40.0))
        if rem < min_meaningful_remove_sec or dur - rem < 55:
            break
        left_dur = (dur - rem) / 2
        a0 = float(b["start"])
        a1 = a0 + left_dur
        r0, r1 = a1, a1 + rem
        b0, b1 = r1, float(b["end"])
        left = dict(b)
        left.update(
            {
                "start": round(a0, 3),
                "end": round(a1, 3),
                "duration": round(a1 - a0, 3),
                "recommended_action": "KEEP",
                "event_window_protected": False,
                "reasons": list(b.get("reasons") or []) + ["pro_split_left"],
            }
        )
        mid = dict(b)
        mid.update(
            {
                "start": round(r0, 3),
                "end": round(r1, 3),
                "duration": round(r1 - r0, 3),
                "recommended_action": "REMOVE",
                "keep_for_continuity": False,
                "event_window_protected": False,
                "reasons": ["pro_pacing_remove"],
                "average_edit_score": float(b.get("average_edit_score") or 0) - 2,
                "minimum_edit_score": float(b.get("minimum_edit_score") or 0) - 2,
            }
        )
        right = dict(b)
        right.update(
            {
                "start": round(b0, 3),
                "end": round(b1, 3),
                "duration": round(b1 - b0, 3),
                "recommended_action": "KEEP",
                "event_window_protected": False,
                "reasons": list(b.get("reasons") or []) + ["pro_split_right"],
            }
        )
        out = out[:i] + [left, mid, right] + out[i + 1 :]
        meta["pacing_removes"] += 1
    out = coalesce_same_action_blocks(out)

    # re-id
    for i, b in enumerate(out):
        b["block_id"] = f"b{i:04d}"
    return out, meta


def coalesce_same_action_blocks(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Merge adjacent blocks with same recommended_action into longer professional shots."""
    if not blocks:
        return []
    out: list[dict[str, Any]] = []
    for b in blocks:
        if out and out[-1].get("recommended_action") == b.get("recommended_action"):
            prev = out[-1]
            # only coalesce if contiguous in time (±1.5s)
            if abs(float(prev["end"]) - float(b["start"])) <= 1.5:
                prev["end"] = float(b["end"])
                prev["duration"] = round(float(prev["end"]) - float(prev["start"]), 3)
                prev["segments"] = list(prev.get("segments") or []) + list(b.get("segments") or [])
                prev["segment_count"] = len(prev["segments"])
                scores = [
                    float(prev.get("average_edit_score") or 0),
                    float(b.get("average_edit_score") or 0),
                ]
                prev["average_edit_score"] = round(sum(scores) / 2, 2)
                prev["minimum_edit_score"] = min(
                    float(prev.get("minimum_edit_score") or 0),
                    float(b.get("minimum_edit_score") or 0),
                )
                prev["maximum_edit_score"] = max(
                    float(prev.get("maximum_edit_score") or 0),
                    float(b.get("maximum_edit_score") or 0),
                )
                if b.get("keep_for_continuity"):
                    prev["keep_for_continuity"] = True
                if b.get("event_window_protected"):
                    prev["event_window_protected"] = True
                if b.get("bad_cut_prevented") or prev.get("bad_cut_prevented"):
                    prev["bad_cut_prevented"] = True
                continue
        nb = dict(b)
        nb["block_id"] = f"b{len(out):04d}"
        out.append(nb)
    return out


def block_rhythm_stats(blocks: list[dict[str, Any]]) -> dict[str, Any]:
    """Professional cut rhythm from FINAL EDIT BLOCKs (KEEP shots)."""
    keep = [b for b in blocks if b.get("recommended_action") in ("KEEP", "SHORTEN")]
    durs = [float(b.get("duration") or 0) for b in keep]
    # cuts = transitions between keep and remove polarity
    cuts = 0
    for i in range(1, len(blocks)):
        a = blocks[i - 1].get("recommended_action") in ("KEEP", "SHORTEN")
        b = blocks[i].get("recommended_action") in ("KEEP", "SHORTEN")
        if a != b:
            cuts += 1
    total = sum(float(b.get("duration") or 0) for b in blocks) or 1.0
    keep_timeline = sum(durs) or 1.0
    micro = sum(1 for d in durs if d < 8.0)
    sd = sorted(durs)
    return {
        "final_edit_blocks": len(blocks),
        "keep_blocks": len(keep),
        "cuts": cuts,
        "cuts_per_minute": round(cuts / (keep_timeline / 60.0), 2) if keep_timeline else 0.0,
        "cuts_per_minute_source": round(cuts / (total / 60.0), 2),
        "median_final_shot_duration": round(sd[len(sd) // 2], 2) if sd else 0.0,
        "shortest_shot": round(min(durs), 2) if durs else 0.0,
        "longest_shot": round(max(durs), 2) if durs else 0.0,
        "micro_cut_count": micro,
        "mean_shot_duration": round(sum(durs) / len(durs), 2) if durs else 0.0,
    }


def write_edit_blocks(blocks: list[dict[str, Any]], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "EDIT_BLOCKS.json"
    path.write_text(
        json.dumps({"schema": "EDIT_BLOCKS_v1", "block_count": len(blocks), "blocks": blocks}, indent=2, ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )
    lines = [f"EDIT_BLOCKS n={len(blocks)}", ""]
    for b in blocks:
        lines.append(
            f"{b['block_id']} {b['start']:.1f}–{b['end']:.1f}s ({b['duration']:.1f}s) "
            f"{b['recommended_action']:8} story={b.get('story_role')} "
            f"loc={b.get('location')} road={b.get('road') or '-'} segs={b['segment_count']} "
            f"score={b.get('average_edit_score')}"
        )
    (out_dir / "EDIT_BLOCKS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
