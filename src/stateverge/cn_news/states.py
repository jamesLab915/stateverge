"""StatevergeCN event lifecycle states — authoritative vocabulary.

Phase 1 (ingest-only) only ever produces: DETECTED, WATCHING, CANDIDATE,
READY_FOR_LLM. Everything from DRAFTING onward belongs to later phases and
exists here so the schema doesn't need to change when they're built.
"""
from __future__ import annotations

ALL_STATES = (
    "DETECTED",
    "WATCHING",
    "CANDIDATE",
    "VERIFYING",
    "UNVERIFIED_HOLD",
    "READY_FOR_LLM",
    "DRAFTING",
    "NEEDS_REVIEW",
    "REJECTED",
    "APPROVED",
    "PUBLISHED",
    "TRACKING",
    "ARCHIVED",
    "ERROR",
)

#  DETECTED / WATCHING / CANDIDATE / VERIFYING / READY_FOR_LLM are re-derived
#  from the heat score on every ingest cycle (Phase 1 is purely observational —
#  no LLM calls, no publishing happen from these states), so they can move
#  freely between each other, up or down, as the score changes. Only DRAFTING
#  onward is a real one-way workflow that needs strict gating.
_HEAT_BAND_STATES = frozenset({"DETECTED", "WATCHING", "CANDIDATE", "VERIFYING", "READY_FOR_LLM"})

TRANSITIONS: dict[str, frozenset[str]] = {
    **{s: (_HEAT_BAND_STATES - {s}) | {"ARCHIVED"} for s in _HEAT_BAND_STATES},
    "UNVERIFIED_HOLD": frozenset({"VERIFYING", "ARCHIVED"}),
    # READY_FOR_LLM keeps its heat-band edges (can still fall back if the score
    # cools) plus the one-way forward edge into the real Phase 3 workflow.
    "READY_FOR_LLM": (_HEAT_BAND_STATES - {"READY_FOR_LLM"}) | {"ARCHIVED", "DRAFTING", "ERROR"},
    # Event-level status stops tracking the review back-and-forth in detail —
    # that lives in drafts.status instead. The event just needs to record
    # "a draft exists" (DRAFTING) and "a human approved and it went out"
    # (PUBLISHED), so DRAFTING can go straight to PUBLISHED once a human signs off.
    "DRAFTING": frozenset({"NEEDS_REVIEW", "PUBLISHED", "ARCHIVED", "ERROR"}),
    "NEEDS_REVIEW": frozenset({"APPROVED", "REJECTED"}),
    "REJECTED": frozenset({"DRAFTING", "ARCHIVED"}),
    "APPROVED": frozenset({"PUBLISHED"}),
    "PUBLISHED": frozenset({"TRACKING"}),
    "TRACKING": frozenset({"CANDIDATE", "ARCHIVED"}),  # material update loops back
    "ARCHIVED": frozenset(),
    "ERROR": frozenset({"CANDIDATE", "ARCHIVED"}),
}


def can_transition(current: str, target: str) -> bool:
    return target in TRANSITIONS.get(current, frozenset())


def heat_band(score: float) -> str:
    if score >= 75:
        return "high_priority"
    if score >= 60:
        return "ready_for_llm"
    if score >= 40:
        return "create_event_no_llm"
    return "discard_or_watch"
