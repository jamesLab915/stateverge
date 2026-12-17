"""Rhythm compressor — shorten long uniform runs without breaking journey continuity."""

from __future__ import annotations

from typing import Any


def compress_uniform_runs(
    segments: list[dict[str, Any]],
    *,
    target_keep_ratio: float = 0.62,
    original_duration: float,
) -> list[dict[str, Any]]:
    """
    Within long identical scene_type runs, keep bookends + every Nth beat;
    SHORTEN or REMOVE fillers. Never touch PROTECTED.
    """
    if original_duration <= 0 or not segments:
        return segments
    out = [dict(s) for s in segments]

    def kept() -> float:
        return sum(
            float(s.get("shorten_to_sec") or s["duration"])
            for s in out
            if s.get("decision") in ("KEEP", "SHORTEN", "PROTECTED")
        )

    # Group runs by scene_type
    i = 0
    n = len(out)
    while i < n:
        j = i + 1
        while j < n and out[j].get("scene_type") == out[i].get("scene_type"):
            j += 1
        run_len = j - i
        if run_len >= 8:
            # keep first, last, and every 4th in middle; shorten/remove fillers in blocks
            for k in range(i, j):
                if out[k].get("decision") == "PROTECTED" or out[k].get("keep_for_continuity"):
                    continue
                if out[k].get("is_highlight"):
                    continue
                offset = k - i
                if offset == 0 or offset == run_len - 1:
                    out[k]["decision"] = "KEEP"
                    continue
                # Blocks of 6: 3 KEEP + SHORTEN + 2 REMOVE → compressible without micro-cuts
                mod = offset % 6
                if mod in (0, 1, 2):
                    out[k]["decision"] = "KEEP"
                    out[k]["reasons"] = list(out[k].get("reasons") or []) + ["rhythm_keep_beat"]
                elif mod == 3:
                    out[k]["decision"] = "SHORTEN"
                    out[k]["shorten_to_sec"] = min(float(out[k]["duration"]), 10.0)
                    out[k]["reasons"] = list(out[k].get("reasons") or []) + ["rhythm_shorten"]
                else:
                    out[k]["decision"] = "REMOVE"
                    out[k]["reasons"] = list(out[k].get("reasons") or []) + ["rhythm_remove_filler"]
        i = j

    # If still too long vs target, demote lowest-score KEEP (not protected/bookend/highlight)
    target = original_duration * target_keep_ratio
    candidates = sorted(
        [
            s for s in out
            if s.get("decision") == "KEEP"
            and not s.get("continuity_protected")
            and not s.get("is_highlight")
            and s["segment_id"] not in (out[0]["segment_id"], out[-1]["segment_id"])
        ],
        key=lambda x: float(x.get("edit_score") or 0),
    )
    for s in candidates:
        if kept() <= target * 1.05:
            break
        for row in out:
            if row["segment_id"] == s["segment_id"]:
                row["decision"] = "SHORTEN"
                row["shorten_to_sec"] = min(float(row["duration"]), 2.5)
                row["reasons"] = list(row.get("reasons") or []) + ["pace_trim"]
                break

    # second pass: convert some SHORTEN to REMOVE if still over
    if kept() > target * 1.15:
        for row in out:
            if kept() <= target * 1.05:
                break
            if row.get("decision") == "SHORTEN" and not row.get("continuity_protected"):
                row["decision"] = "REMOVE"
                row["reasons"] = list(row.get("reasons") or []) + ["pace_remove"]

    return out
