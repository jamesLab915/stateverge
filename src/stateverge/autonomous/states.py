"""Asset lifecycle states — authoritative vocabulary."""

from __future__ import annotations

ALL_STATES = (
    "DISCOVERED",
    "INGESTED",
    "PROXIED",
    "ANALYZING",
    "ANALYZED",
    "CLASSIFIED",
    "VALUE_SCORED",
    "REJECTED",
    "SELECTED",
    "EDIT_PLANNED",
    "EDITING",
    "RENDERED",
    "QC_FAILED",
    "QC_PASSED",
    "METADATA_READY",
    "UPLOAD_PENDING",
    "UPLOADED",
    "SCHEDULED",
    "PUBLISHED",
    "ANALYTICS_PENDING",
    "LEARNING_PENDING",
    "LEARNING_COMPLETE",
    "ARCHIVED",
    "ERROR",
    "NEEDS_ATTENTION",
)

# Allowed transitions (from → frozenset(to))
TRANSITIONS: dict[str, frozenset[str]] = {
    "DISCOVERED": frozenset({"INGESTED", "ERROR", "ARCHIVED"}),
    "INGESTED": frozenset({"ANALYZING", "ANALYZED", "ERROR"}),
    "PROXIED": frozenset({"ANALYZING", "ANALYZED", "ERROR"}),
    "ANALYZING": frozenset({"ANALYZED", "ERROR"}),
    "ANALYZED": frozenset({"CLASSIFIED", "VALUE_SCORED", "ERROR"}),
    "CLASSIFIED": frozenset({"VALUE_SCORED", "REJECTED", "SELECTED", "ERROR"}),
    "VALUE_SCORED": frozenset({"SELECTED", "REJECTED", "ARCHIVED", "ERROR"}),
    "REJECTED": frozenset({"ARCHIVED", "SELECTED"}),  # can reopen
    "SELECTED": frozenset({"EDIT_PLANNED", "REJECTED", "ERROR"}),
    "EDIT_PLANNED": frozenset({"EDITING", "RENDERED", "ERROR"}),
    "EDITING": frozenset({"RENDERED", "EDIT_PLANNED", "ERROR", "NEEDS_ATTENTION"}),
    "RENDERED": frozenset({"QC_PASSED", "QC_FAILED", "ERROR"}),
    "QC_FAILED": frozenset({"EDITING", "EDIT_PLANNED", "NEEDS_ATTENTION", "ARCHIVED"}),
    "QC_PASSED": frozenset({"METADATA_READY", "ERROR"}),
    "METADATA_READY": frozenset({"UPLOAD_PENDING", "UPLOADED", "ERROR", "NEEDS_ATTENTION"}),
    "UPLOAD_PENDING": frozenset({"UPLOADED", "SCHEDULED", "ERROR", "NEEDS_ATTENTION", "METADATA_READY"}),
    "UPLOADED": frozenset({"SCHEDULED", "PUBLISHED", "ANALYTICS_PENDING", "ERROR"}),
    "SCHEDULED": frozenset({"PUBLISHED", "ANALYTICS_PENDING", "ERROR"}),
    "PUBLISHED": frozenset({"ANALYTICS_PENDING", "LEARNING_PENDING", "ERROR"}),
    "ANALYTICS_PENDING": frozenset({"LEARNING_PENDING", "LEARNING_COMPLETE", "ERROR"}),
    "LEARNING_PENDING": frozenset({"LEARNING_COMPLETE", "ERROR"}),
    "LEARNING_COMPLETE": frozenset({"ARCHIVED", "ANALYTICS_PENDING"}),
    "ARCHIVED": frozenset({"SELECTED"}),
    "ERROR": frozenset({"INGESTED", "ANALYZED", "SELECTED", "EDIT_PLANNED", "NEEDS_ATTENTION", "ARCHIVED"}),
    "NEEDS_ATTENTION": frozenset({"INGESTED", "ANALYZED", "EDIT_PLANNED", "UPLOAD_PENDING", "ARCHIVED"}),
}


def can_transition(src: str, dst: str) -> bool:
    if src == dst:
        return True
    return dst in TRANSITIONS.get(src, frozenset())
