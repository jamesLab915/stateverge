"""English inspiration lines for Public Domain Classic MVs (NYC cinematic tone)."""
from __future__ import annotations

import random

_QUOTES: list[str] = [
    "Keep going.",
    "Your story is not finished.",
    "The road feels long, but you are still moving.",
    "One day, you will thank yourself for not quitting.",
    "Even here, there is hope.",
    "The light still shines, even in the darkest night.",
    "Some chapters hurt — keep reading.",
    "You are closer than you think.",
    "Rest is not failure. It is part of the journey.",
    "Grace meets you where strength runs out.",
    "Breathe. You are still here.",
    "Small steps count.",
    "Tomorrow can be softer.",
    "You are not alone in this.",
    "Hold on to the quiet hope.",
    "This season will pass.",
    "Timeless music, timeless grace.",
    "In the hush of the city, peace finds you.",
    "Let the melody carry what words cannot.",
    "The night is wide, but dawn is patient.",
    "What endures is worth the wait.",
    "Still waters run deep.",
    "Every note is a small prayer for calm.",
    "The harbor waits; the light returns.",
    "Walk gently. The path is yours.",
    "Ancient songs, new morning.",
    "In stillness, strength gathers.",
    "The skyline remembers; so will you.",
    "Peace is not the absence of storm — it is trust inside it.",
    "You have come through nights before this one.",
]


def pick_quotes(*, count: int = 22, seed: int | None = None) -> list[str]:
    rng = random.Random(seed)
    pool = list(_QUOTES)
    rng.shuffle(pool)
    if count >= len(pool):
        return pool
    return pool[:count]
