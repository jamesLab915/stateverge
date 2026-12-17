#!/usr/bin/env python3
"""Seed Overnight Ambient batch files 002-010 (songs 11-100)."""
from __future__ import annotations

import json
from pathlib import Path

from overnight_ambient_song_factory import song_for_id

REPO = Path(__file__).resolve().parents[2]
BATCHES_DIR = REPO / "data" / "music_library" / "overnight_ambient" / "batches"
BATCH_001_PATH = BATCHES_DIR / "overnight_batch_001.json"
CHANNEL = "StateVerge Music Overnight Ambient"


def load_existing_batch_001() -> dict[str, object]:
    raw = json.loads(BATCH_001_PATH.read_text(encoding="utf-8"))
    songs = raw.get("songs")
    if not isinstance(songs, list) or len(songs) != 10:
        raise ValueError("overnight_batch_001.json must contain exactly 10 songs")
    return raw


def build_batch_payload(batch_num: int) -> dict[str, object]:
    if batch_num < 2 or batch_num > 10:
        raise ValueError("batch_num must be in range 2..10")
    start_song_id = (batch_num - 1) * 10 + 1
    end_song_id = batch_num * 10
    songs = [song_for_id(song_id) for song_id in range(start_song_id, end_song_id + 1)]
    return {
        "batch_id": f"overnight_batch_{batch_num:03d}",
        "channel": CHANNEL,
        "songs": songs,
    }


def write_generated_batches() -> tuple[int, int]:
    BATCHES_DIR.mkdir(parents=True, exist_ok=True)
    written_batches = 0
    written_songs = 0
    for batch_num in range(2, 11):
        payload = build_batch_payload(batch_num)
        out_path = BATCHES_DIR / f"overnight_batch_{batch_num:03d}.json"
        out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written_batches += 1
        written_songs += len(payload["songs"])
    return written_batches, written_songs


def main() -> None:
    batch_001 = load_existing_batch_001()
    n_existing = len(batch_001["songs"])
    n_batches, n_songs = write_generated_batches()
    print(f"Loaded existing overnight_batch_001.json with {n_existing} songs (kept as-is).")
    print(f"Generated {n_batches} batch files (overnight_batch_002..010) with {n_songs} songs.")
    print(f"Output directory: {BATCHES_DIR}")


if __name__ == "__main__":
    main()

