"""Write short driving-aware lines. Never unsourced history."""

from __future__ import annotations

from typing import Any


def write_script(plan: dict[str, Any]) -> dict[str, Any]:
    lines = []
    for c in plan.get("cues") or []:
        lines.append({
            "start": c["start"],
            "end": c["end"],
            "text": c["text"],
            "source_urls": c.get("source_urls") or [],
        })
    return {
        "schema": "narration_script_v3",
        "lines": lines,
        "count": len(lines),
        "tts_required": False,
    }
