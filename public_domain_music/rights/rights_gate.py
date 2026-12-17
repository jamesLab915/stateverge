"""RIGHTS_GATE — only VERIFIED_PUBLIC_DOMAIN enters production."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from public_domain_music.rights.rights_verifier import (
    PRODUCTION_ALLOWED,
    RightsRecord,
    verify_candidate,
)


@dataclass
class GateResult:
    track_id: str
    status: str
    production_allowed: bool
    reason: str
    record: RightsRecord


def evaluate_candidate(candidate: dict[str, Any]) -> GateResult:
    rec = verify_candidate(candidate)
    status = rec.overall_status()
    allowed = status in PRODUCTION_ALLOWED

    if status == "COPYRIGHTED":
        reason = "COPYRIGHTED — blocked"
    elif status == "UNCERTAIN":
        reason = "UNCERTAIN — default block; needs manual verification"
    elif status == "LIKELY_PUBLIC_DOMAIN":
        reason = "LIKELY_PUBLIC_DOMAIN — research only, not production"
    elif not allowed:
        reason = f"{status} — not in production allowlist"
    else:
        reason = "VERIFIED_PUBLIC_DOMAIN — production allowed"

    return GateResult(
        track_id=rec.track_id,
        status=status,
        production_allowed=allowed,
        reason=reason,
        record=rec,
    )


def filter_production_candidates(candidates: list[dict[str, Any]]) -> tuple[list[GateResult], list[GateResult]]:
    passed: list[GateResult] = []
    blocked: list[GateResult] = []
    for c in candidates:
        r = evaluate_candidate(c)
        (passed if r.production_allowed else blocked).append(r)
    return passed, blocked
