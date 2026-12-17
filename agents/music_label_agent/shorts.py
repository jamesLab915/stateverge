"""Short test candidates — hook windows for 15/30/60s."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
_SCRIPTS = REPO / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from music_shorts.climax import detect_climax  # noqa: E402


def build_short_candidates(audio_path: Path) -> dict[str, Any]:
    """Identify strongest hook windows for internal short evaluation."""
    out: dict[str, Any] = {"source": str(audio_path), "candidates": []}
    for dur in (15.0, 30.0, 60.0):
        try:
            c = detect_climax(audio_path, clip_dur=dur)
            out["candidates"].append(
                {
                    "duration_sec": dur,
                    "start_sec": c.start,
                    "peak_sec": c.peak,
                    "method": c.method,
                    "total_sec": c.total,
                }
            )
        except Exception as exc:  # noqa: BLE001
            out["candidates"].append({"duration_sec": dur, "error": str(exc)})
    if out["candidates"]:
        best = max(
            (x for x in out["candidates"] if "start_sec" in x),
            key=lambda x: x.get("peak_sec", 0),
            default=None,
        )
        out["strongest_hook_window"] = best
    return out
