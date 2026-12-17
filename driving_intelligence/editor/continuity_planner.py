"""CONTINUITY_SCORE — penalize borough ping-pong without a story reason."""

from __future__ import annotations

from typing import Any


def score_continuity(shots: list[dict[str, Any]], story: dict[str, Any] | None = None) -> dict[str, Any]:
    jumps = 0
    prev = None
    seq = []
    for sh in shots:
        b = sh.get("borough") or sh.get("road_name") or "UNKNOWN"
        seq.append(b)
        if prev and b != prev and b != "UNKNOWN" and prev != "UNKNOWN":
            jumps += 1
        if b != "UNKNOWN":
            prev = b
    n = max(1, len(shots) - 1)
    score = max(0.0, 100.0 - jumps * 18.0)
    pingpong = False
    if len(seq) >= 4:
        # A B A B pattern
        compact = [x for x in seq if x != "UNKNOWN"]
        if len(compact) >= 4 and compact[0] == compact[2] and compact[1] == compact[3] and compact[0] != compact[1]:
            pingpong = True
            score -= 25
    return {
        "CONTINUITY_SCORE": round(max(0.0, score), 2),
        "borough_jumps": jumps,
        "pingpong": pingpong,
        "sequence": seq[:40],
        "ok": score >= 60 and not pingpong,
    }
