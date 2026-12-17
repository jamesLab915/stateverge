"""Narration timeline + SRT (no TTS required)."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def _ts(sec: float) -> str:
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int((sec - int(sec)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(script: dict[str, Any], dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    chunks = []
    for i, line in enumerate(script.get("lines") or [], 1):
        chunks.append(
            f"{i}\n{_ts(float(line['start']))} --> {_ts(float(line['end']))}\n{line['text']}\n"
        )
    dest.write_text("\n".join(chunks) + ("\n" if chunks else ""), encoding="utf-8")
    return dest


def write_script_json(script: dict[str, Any], dest: Path) -> Path:
    import json

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(script, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return dest
