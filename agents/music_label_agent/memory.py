"""Strategy memory — jsonl persistence for Autonomous Music Label V2."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.music_label_agent.paths import ensure_dirs


def _append_jsonl(name: str, row: dict[str, Any]) -> Path:
    paths = ensure_dirs()
    p = paths["memory"] / name
    row.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return p


def append_experiment(row: dict[str, Any]) -> Path:
    return _append_jsonl("experiments.jsonl", row)


def append_strategy(row: dict[str, Any]) -> Path:
    return _append_jsonl("strategies.jsonl", row)


def append_song(row: dict[str, Any]) -> Path:
    return _append_jsonl("songs.jsonl", row)


def append_winner(row: dict[str, Any]) -> Path:
    return _append_jsonl("winners.jsonl", row)


def append_failure(row: dict[str, Any]) -> Path:
    return _append_jsonl("failures.jsonl", row)


def append_youtube_snapshot(row: dict[str, Any]) -> Path:
    return _append_jsonl("youtube_snapshots.jsonl", row)


def append_learning(row: dict[str, Any]) -> Path:
    return _append_jsonl("generation_learning.jsonl", row)


def read_jsonl(name: str, *, limit: int = 200) -> list[dict[str, Any]]:
    p = ensure_dirs()["memory"] / name
    if not p.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows[-limit:]


def memory_summary() -> dict[str, Any]:
    return {
        "experiments": len(read_jsonl("experiments.jsonl")),
        "strategies": len(read_jsonl("strategies.jsonl")),
        "songs": len(read_jsonl("songs.jsonl")),
        "winners": read_jsonl("winners.jsonl", limit=5),
        "failures": read_jsonl("failures.jsonl", limit=5),
        "learning": read_jsonl("generation_learning.jsonl", limit=3),
    }
