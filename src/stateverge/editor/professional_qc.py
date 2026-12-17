"""Professional edit quality scores for preview / EDL."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from stateverge.autonomous.qc import qc_media
from stateverge.editor.cut_rhythm_guard import detect_over_editing


def professional_qc(
    *,
    preview_path: Path | None,
    segments: list[dict[str, Any]],
    edl: dict[str, Any] | None = None,
    edit_blocks: list[dict[str, Any]] | None = None,
    block_stats: dict[str, Any] | None = None,
    micro_gap_meta: dict[str, Any] | None = None,
    bad_cut_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    over = detect_over_editing(segments)
    cut_score = 100.0
    cont_score = 100.0
    flags: list[str] = []

    if over.get("over_editing"):
        cut_score -= 25
        flags.extend(list(over.get("flags") or [])[:8])
    # Prefer block-level rhythm when available
    cpm = float((block_stats or {}).get("cuts_per_minute") or over.get("cuts_per_min") or 0)
    if cpm > 6:
        cut_score -= min(30, (cpm - 6) * 4)
        flags.append("jump_cut_risk")
    short_ratio = float(over.get("short_keep_run_ratio") or over.get("short_clip_ratio") or 0)
    if short_ratio > 0.4 and not edit_blocks:
        cut_score -= 15
        flags.append("fragmented_keeps")
    micro = int((block_stats or {}).get("micro_cut_count") or 0)
    if edit_blocks and micro > max(3, len(edit_blocks) // 8):
        cut_score -= 10
        flags.append("micro_cut_blocks")

    # Continuity: penalize REMOVE of protected / bridge / tunnel
    continuity_breaks = 0
    for s in segments:
        st = str(s.get("scene_type") or "").lower()
        if s.get("decision") == "REMOVE" and (s.get("continuity_protected") or st in ("bridge", "tunnel")):
            cont_score -= 20
            continuity_breaks += 1
            flags.append(f"continuity_break:{s.get('segment_id')}")
        if s.get("decision") == "PROTECTED":
            cont_score = min(100.0, cont_score + 1)

    # Bookends should not be REMOVE
    if segments:
        if segments[0].get("decision") == "REMOVE" or segments[-1].get("decision") == "REMOVE":
            cont_score -= 15
            flags.append("bookend_removed")

    bad_risk_count = 0
    if bad_cut_meta:
        bad_risk_count = int(bad_cut_meta.get("risk_count") or 0)
    elif edit_blocks:
        bad_risk_count = sum(1 for b in edit_blocks if b.get("cut_risk"))

    media = None
    media_pen = 0
    if preview_path and preview_path.is_file():
        media = qc_media(preview_path)
        if not media.get("ok"):
            media_pen = 20
            flags.extend([f"media:{x}" for x in (media.get("failures") or [])])
        # black/frozen NOT AVAILABLE with certainty — mark
        media["black_frames"] = "NOT_AVAILABLE"
        media["frozen_frames"] = "NOT_AVAILABLE"
        media["duplicate_frames"] = "NOT_AVAILABLE"
        media["audio_pops"] = "SOFTENED_AT_CUTS_HEURISTIC"
    else:
        media_pen = 5
        flags.append("preview_missing")

    cut_score = max(0.0, min(100.0, cut_score))
    cont_score = max(0.0, min(100.0, cont_score))
    pro = 0.4 * cut_score + 0.4 * cont_score + 0.2 * (100 - media_pen * 3)
    pro = max(0.0, min(100.0, pro))

    return {
        "CUT_QUALITY_SCORE": round(cut_score, 2),
        "CONTINUITY_SCORE": round(cont_score, 2),
        "PROFESSIONAL_EDIT_SCORE": round(pro, 2),
        "over_editing": over,
        "flags": flags[:30],
        "media_qc": media,
        "analysis_segments": len(segments),
        "final_edit_blocks": len(edit_blocks or []),
        "cuts_per_minute": cpm,
        "median_final_shot_duration": (block_stats or {}).get("median_final_shot_duration"),
        "micro_cut_count": micro,
        "bad_cut_risk_count": bad_risk_count,
        "continuity_break_count": continuity_breaks,
        "micro_gaps_repaired": (micro_gap_meta or {}).get("micro_gaps_repaired"),
        "block_rhythm": block_stats,
        "checks": {
            "bad_cuts": "HEURISTIC",
            "black_frames": "NOT_AVAILABLE",
            "frozen_frames": "NOT_AVAILABLE",
            "duplicate_frames": "NOT_AVAILABLE",
            "very_short_accidental_clips": short_ratio,
            "audio_pops": "HEURISTIC_FADE",
            "unexpected_silence": "NOT_AVAILABLE",
        },
    }
