"""Continuity engine wrapper — journey-aware KEEP/SHORTEN/PROTECT."""

from __future__ import annotations

from typing import Any

from stateverge.editor.continuity import apply_continuity_protection, continuity_score


def run_continuity_pass(segments: list[dict[str, Any]], *, protect_min: float = 80.0) -> list[dict[str, Any]]:
    """
    Never use score-alone deletes for route-critical moments.
    Second pass can upgrade REMOVE → SHORTEN/PROTECTED.
    """
    # First fill continuity fields
    enriched = []
    for i, seg in enumerate(segments):
        prev = segments[i - 1] if i > 0 else None
        nxt = segments[i + 1] if i + 1 < len(segments) else None
        c = continuity_score(seg, prev=prev, nxt=nxt, geo_conf=float(seg.get("geo_confidence") or 0))
        s = dict(seg)
        s.update(c)
        enriched.append(s)

    protected = apply_continuity_protection(enriched, protect_min=protect_min)

    # Soften neighboring REMOVEs around protected
    for i, seg in enumerate(protected):
        if seg.get("decision") != "PROTECTED":
            continue
        for j in (i - 1, i + 1):
            if 0 <= j < len(protected) and protected[j].get("decision") == "REMOVE":
                protected[j] = dict(protected[j])
                protected[j]["decision"] = "SHORTEN"
                reasons = list(protected[j].get("reasons") or [])
                reasons.append("neighbor_of_protected")
                protected[j]["reasons"] = reasons
    return protected
