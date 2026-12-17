"""Unified Edit Decision List (EDL) writer."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from stateverge.editor.config import artifacts_dir, load_editor_config


def build_edl(
    *,
    asset_id: str,
    source: str,
    segments: list[dict[str, Any]],
    grammar: dict[str, Any],
    cold_open: dict[str, Any] | None,
    audio_plan: dict[str, Any],
    quality_prediction: dict[str, Any] | None = None,
    model_version: str = "editor_v2_heuristic_1",
) -> dict[str, Any]:
    by_decision: dict[str, list[dict[str, Any]]] = {
        "KEEP": [], "REMOVE": [], "SHORTEN": [], "PROTECTED": [],
    }
    for s in segments:
        d = str(s.get("decision") or "KEEP")
        if d not in by_decision:
            d = "KEEP"
        by_decision[d].append(
            {
                "segment_id": s["segment_id"],
                "start_time": s["start_time"],
                "end_time": s["end_time"],
                "duration": s["duration"],
                "edit_score": s.get("edit_score"),
                "shorten_to_sec": s.get("shorten_to_sec"),
                "reasons": s.get("reasons") or [],
            }
        )

    keep_dur = sum(
        float(s.get("shorten_to_sec") or s["duration"])
        for s in segments
        if s.get("decision") in ("KEEP", "SHORTEN", "PROTECTED")
    )
    remove_dur = sum(float(s["duration"]) for s in segments if s.get("decision") == "REMOVE")
    reasons = []
    for s in segments:
        if s.get("decision") in ("KEEP", "PROTECTED") and s.get("reasons"):
            reasons.extend(list(s["reasons"])[:2])
    reasoning_summary = list(dict.fromkeys(reasons))[:12]

    return {
        "schema": "editor_v2_edl",
        "model_version": model_version,
        "source": source,
        "asset_id": asset_id,
        "segments": by_decision,
        "cold_open": cold_open,
        "timeline": grammar.get("timeline") or [],
        "audio_plan": audio_plan,
        "transition_plan": {
            "prefer_cut": True,
            "crossfade_sec": 0.12,
            "forbidden": ["tiktok_zoom", "random_speed_ramp", "flashy_wipes"],
        },
        "reasoning_summary": reasoning_summary,
        "quality_prediction": quality_prediction or {},
        "stats": {
            "segment_count": len(segments),
            "keep_shorten_protected_sec": round(keep_dur, 2),
            "remove_sec": round(remove_dur, 2),
        },
        "grammar": grammar.get("grammar"),
    }


def build_edl_from_blocks(
    *,
    asset_id: str,
    source: str,
    blocks: list[dict[str, Any]],
    segments: list[dict[str, Any]],
    cold_open: dict[str, Any] | None,
    audio_plan: dict[str, Any],
    quality_prediction: dict[str, Any] | None = None,
    model_version: str = "editor_v2_heuristic_1",
    block_stats: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """EDL driven by EDIT_BLOCKs — one timeline row per professional shot, not per 5s DNA."""
    by_decision: dict[str, list[dict[str, Any]]] = {
        "KEEP": [], "REMOVE": [], "SHORTEN": [], "PROTECTED": [],
    }
    timeline: list[dict[str, Any]] = []
    if cold_open:
        timeline.append(
            {
                "phase": "COLD_OPEN",
                "segment_id": cold_open.get("segment_id") or "cold_open",
                "start_time": cold_open.get("start_time"),
                "end_time": cold_open.get("end_time"),
                "decision": "KEEP",
                "block_id": "cold_open",
            }
        )
    for b in blocks:
        action = str(b.get("recommended_action") or "KEEP")
        if action == "REMOVE":
            by_decision["REMOVE"].append(
                {
                    "block_id": b.get("block_id"),
                    "segment_id": b.get("block_id"),
                    "start_time": b["start"],
                    "end_time": b["end"],
                    "duration": b["duration"],
                    "edit_score": b.get("average_edit_score"),
                    "reasons": b.get("reasons") or [],
                }
            )
            continue
        # KEEP / SHORTEN as active timeline clips
        end = float(b["end"])
        if action == "SHORTEN" and b.get("shorten_to_sec"):
            end = float(b["start"]) + float(b["shorten_to_sec"])
        row = {
            "phase": b.get("story_role") or "TRAVEL",
            "segment_id": b.get("block_id"),
            "block_id": b.get("block_id"),
            "start_time": b["start"],
            "end_time": end,
            "decision": action if action != "PROTECTED" else "KEEP",
            "story_role": b.get("story_role"),
            "road": b.get("road"),
            "location": b.get("location"),
            "cut_risk": b.get("cut_risk"),
        }
        timeline.append(row)
        key = "SHORTEN" if action == "SHORTEN" else "KEEP"
        if b.get("keep_for_continuity") or b.get("event_window_protected"):
            key = "PROTECTED"
        by_decision[key].append(
            {
                "block_id": b.get("block_id"),
                "segment_id": b.get("block_id"),
                "start_time": b["start"],
                "end_time": end,
                "duration": round(end - float(b["start"]), 3),
                "edit_score": b.get("average_edit_score"),
                "shorten_to_sec": b.get("shorten_to_sec"),
                "reasons": b.get("reasons") or [],
                "story_role": b.get("story_role"),
                "road": b.get("road"),
                "location": b.get("location"),
            }
        )

    keep_dur = sum(
        float(b.get("shorten_to_sec") or b["duration"] * 0.55)
        if b.get("recommended_action") == "SHORTEN"
        else float(b["duration"])
        for b in blocks
        if b.get("recommended_action") in ("KEEP", "SHORTEN")
    )
    remove_dur = sum(float(b["duration"]) for b in blocks if b.get("recommended_action") == "REMOVE")

    return {
        "schema": "editor_v2_edl",
        "model_version": model_version,
        "source": source,
        "asset_id": asset_id,
        "edit_mode": "EDIT_BLOCKS",
        "segments": by_decision,
        "edit_blocks": blocks,
        "cold_open": cold_open,
        "timeline": timeline,
        "audio_plan": audio_plan,
        "transition_plan": {
            "prefer_cut": True,
            "crossfade_sec": 0.12,
            "forbidden": ["tiktok_zoom", "random_speed_ramp", "flashy_wipes"],
        },
        "reasoning_summary": [
            "edit_blocks_not_5s_grid",
            f"analysis_segments={len(segments)}",
            f"final_edit_blocks={len(blocks)}",
        ],
        "quality_prediction": quality_prediction or {},
        "stats": {
            "segment_count": len(segments),
            "edit_block_count": len(blocks),
            "keep_shorten_protected_sec": round(keep_dur, 2),
            "remove_sec": round(remove_dur, 2),
            **(block_stats or {}),
        },
        "grammar": {"mode": "edit_blocks"},
    }


def write_edl(edl: dict[str, Any], *, cfg: dict[str, Any] | None = None) -> dict[str, Path]:
    cfg = cfg or load_editor_config()
    aid = edl["asset_id"]
    d = artifacts_dir(aid, cfg)
    jp = d / "edit_plan.json"
    tp = d / "edit_plan.txt"
    jp.write_text(json.dumps(edl, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        f"Editor V2 EDL — {aid}",
        f"source: {edl.get('source')}",
        f"model: {edl.get('model_version')}",
        "",
        "=== COLD OPEN ===",
    ]
    co = edl.get("cold_open")
    if co:
        lines.append(f"  {co.get('start_time')}–{co.get('end_time')}s score={co.get('score')} — {co.get('reason')}")
    else:
        lines.append("  (none)")
    lines.append("")
    lines.append("=== TIMELINE ===")
    for row in edl.get("timeline") or []:
        lines.append(
            f"  [{row.get('phase')}] {row.get('segment_id')} "
            f"{row.get('start_time')}–{row.get('end_time')} {row.get('decision') or ''}"
        )
    lines.append("")
    for key in ("PROTECTED", "KEEP", "SHORTEN", "REMOVE"):
        items = (edl.get("segments") or {}).get(key) or []
        lines.append(f"=== {key} ({len(items)}) ===")
        for it in items[:40]:
            lines.append(
                f"  {it['segment_id']} {it['start_time']}–{it['end_time']} "
                f"score={it.get('edit_score')} {', '.join((it.get('reasons') or [])[:2])}"
            )
        if len(items) > 40:
            lines.append(f"  ... +{len(items) - 40} more")
        lines.append("")
    lines.append("=== REASONS ===")
    for r in edl.get("reasoning_summary") or []:
        lines.append(f"  - {r}")
    tp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"edit_plan_json": jp, "edit_plan_txt": tp}
