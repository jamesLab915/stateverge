"""Burn-in plan for MV subtitles."""
from __future__ import annotations

from typing import Any

from agents.music_v3_zh.quotes import quotes_schedule


def build_burn_in_plan(
    *,
    title: str,
    artist: str,
    lyrics: str,
    quotes: list[str],
    duration_sec: float = 240.0,
    title_seconds: float = 10.0,
    ending_seconds: float = 6.0,
    seed: int | None = None,
) -> dict[str, Any]:
    quote_cues = quotes_schedule(
        quotes,
        duration_sec,
        skip_start=title_seconds + 2,
        skip_end=ending_seconds + 2,
        seed=seed,
    )
    lyric_lines = [ln.strip() for ln in lyrics.splitlines() if ln.strip() and not ln.strip().startswith("[")]
    return {
        "opening": {
            "start": 0.0,
            "end": title_seconds,
            "lines": [title, f"演唱：{artist}"],
            "style": "OpeningTitle",
        },
        "quotes": quote_cues,
        "lyrics": {
            "layer": "LyricsBottom",
            "line_count": len(lyric_lines),
            "mode": "scroll_even",
        },
        "ending": {
            "start": max(title_seconds + 5, duration_sec - ending_seconds),
            "end": duration_sec - 0.2,
            "lines": ["Thank you for listening.", "StateVerge Music"],
            "style": "EndingCard",
        },
        "rules": [
            "quotes every 20-30 seconds",
            "do not cover important visual areas",
            "cinematic typography",
        ],
    }
