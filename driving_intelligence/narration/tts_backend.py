"""TTS backends: LOCAL | API | DISABLED. Pipeline must not fail if disabled."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from driving_intelligence.backends import tts_speak


def synthesize(script: dict[str, Any], dest_dir: Path) -> dict[str, Any]:
    dest_dir.mkdir(parents=True, exist_ok=True)
    if not script.get("lines"):
        return {"status": "DISABLED", "mode": "DISABLED", "audio": [], "note": "no_cues"}
    audio = []
    for i, line in enumerate(script.get("lines") or []):
        out = dest_dir / f"line_{i:03d}.wav"
        r = tts_speak(str(line.get("text") or ""), out)
        audio.append(r)
        if r.get("status") in ("DISABLED", "NOT_AVAILABLE", "UNAVAILABLE"):
            return {
                "status": r.get("status"),
                "mode": r.get("mode") or "DISABLED",
                "audio": [],
                "note": "TTS unavailable — SRT/JSON still written; video pipeline continues",
            }
    return {"status": "OK", "mode": "API_OR_LOCAL", "audio": audio}
