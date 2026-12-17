"""Capability event extraction from evidence clusters + claims.

NEWS IS INPUT. CAPABILITY CHANGE IS INTELLIGENCE.
Announcements without measurable/delta claims → NO_CAPABILITY_DELTA / ANNOUNCEMENT_ONLY.
"""

from __future__ import annotations

from typing import Any

from stateverge_super_agent.intelligence.utils import new_id, utc_now

CLAIM_TO_CAPABILITY = {
    "CONTEXT_EXPANSION": "LONG_CONTEXT",
    "DURATION_EXPANSION": "VIDEO_LENGTH",
    "COST_REDUCTION": "INFERENCE_COST",
    "SPEED_IMPROVEMENT": "INFERENCE_SPEED",
    "QUALITY_IMPROVEMENT": "LLM_REASONING",
    "OPEN_SOURCE_RELEASE": "OPEN_WEIGHTS",
    "API_AVAILABILITY": "API_AVAILABILITY",
    "CHARACTER_CONSISTENCY": "CHARACTER_CONSISTENCY",
    "MULTI_CHARACTER": "MULTI_CHARACTER",
    "LIP_SYNC": "LIP_SYNC",
    "VIDEO_GENERATION": "VIDEO_GENERATION",
    "MUSIC_GENERATION": "MUSIC_GENERATION",
    "AGENT_AUTONOMY": "AGENT_AUTONOMY",
    "LONG_CONTEXT": "LONG_CONTEXT",
    "LOCAL_DEPLOYMENT": "LOCAL_DEPLOYMENT",
}

DELTA_CLAIM_TYPES = {
    "CONTEXT_EXPANSION",
    "DURATION_EXPANSION",
    "COST_REDUCTION",
    "SPEED_IMPROVEMENT",
    "QUALITY_IMPROVEMENT",
    "OPEN_SOURCE_RELEASE",
    "API_AVAILABILITY",
    "CHARACTER_CONSISTENCY",
    "MULTI_CHARACTER",
    "LIP_SYNC",
    "VIDEO_GENERATION",
    "MUSIC_GENERATION",
    "AGENT_AUTONOMY",
    "LONG_CONTEXT",
    "LOCAL_DEPLOYMENT",
}


def _confidence_label(score: float, has_secondary: bool, has_number: bool) -> str:
    if score >= 0.7 and (has_secondary or has_number):
        return "HIGH"
    if score >= 0.45:
        return "MEDIUM"
    return "LOW"


def _commercial_signal(claim_type: str, capability: str) -> dict[str, Any]:
    hot = {
        "CHARACTER_CONSISTENCY",
        "MULTI_CHARACTER",
        "LIP_SYNC",
        "VIDEO_LENGTH",
        "VIDEO_GENERATION",
        "INFERENCE_COST",
        "MUSIC_GENERATION",
        "AGENT_AUTONOMY",
        "API_AVAILABILITY",
    }
    shifted = capability in hot or claim_type in {"COST_REDUCTION", "DURATION_EXPANSION", "CHARACTER_CONSISTENCY"}
    return {
        "HAS_COMMERCIAL_THRESHOLD_SHIFTED": shifted,
        "NEWLY_ECONOMIC_CANDIDATE": claim_type in {"COST_REDUCTION", "DURATION_EXPANSION", "API_AVAILABILITY"},
        "signal": capability if shifted else None,
    }


WEAK_GENERIC_FLAGS = {"API_AVAILABILITY", "AGENT_AUTONOMY"}


def _is_weak_page_snapshot(cluster: dict[str, Any]) -> bool:
    title = (cluster.get("canonical_title") or "").lower()
    return "page snapshot" in title or title.endswith("page snapshot")


def extract_capability_events(
    clusters: list[dict[str, Any]],
    claims_by_evidence: dict[str, list[dict[str, Any]]],
    taxonomy: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Returns (capability_events, no_delta_records, conflicts)."""
    known = set(taxonomy.get("capabilities") or [])
    events: list[dict[str, Any]] = []
    no_delta: list[dict[str, Any]] = []
    conflicts: list[dict[str, Any]] = []

    for cluster in clusters:
        cluster_claims: list[dict[str, Any]] = []
        for eid in cluster.get("evidence_ids") or []:
            cluster_claims.extend(claims_by_evidence.get(eid) or [])

        actionable = [c for c in cluster_claims if c.get("claim_type") in DELTA_CLAIM_TYPES]
        # Page snapshots: only keep strong/specific claims, not generic API/agent homepage keywords
        if _is_weak_page_snapshot(cluster):
            actionable = [
                c
                for c in actionable
                if c.get("claim_type") not in WEAK_GENERIC_FLAGS
                and (
                    c.get("value") is not None
                    or c.get("claim_type")
                    in {
                        "CHARACTER_CONSISTENCY",
                        "MULTI_CHARACTER",
                        "LIP_SYNC",
                        "VIDEO_GENERATION",
                        "VIDEO_LENGTH",
                        "MUSIC_GENERATION",
                        "OPEN_SOURCE_RELEASE",
                        "DURATION_EXPANSION",
                        "COST_REDUCTION",
                        "CONTEXT_EXPANSION",
                    }
                )
            ]
        announcements = [c for c in cluster_claims if c.get("claim_type") == "ANNOUNCEMENT_ONLY"]

        if not actionable:
            no_delta.append(
                {
                    "record_id": new_id("nodelta"),
                    "cluster_id": cluster["cluster_id"],
                    "event_name": cluster.get("canonical_title"),
                    "organization": cluster.get("organization"),
                    "status": "NO_CAPABILITY_DELTA" if not announcements else "ANNOUNCEMENT_ONLY",
                    "evidence_ids": cluster.get("evidence_ids"),
                    "notes": "No measurable capability delta extracted from cluster",
                    "observed_at": utc_now(),
                    "lineage_id": cluster.get("lineage_id"),
                }
            )
            continue

        # group by capability category
        by_cap: dict[str, list[dict[str, Any]]] = {}
        for c in actionable:
            cap = CLAIM_TO_CAPABILITY.get(c["claim_type"], c["claim_type"])
            if cap not in known and taxonomy.get("allow_dynamic_extension"):
                known.add(cap)
            by_cap.setdefault(cap, []).append(c)

        for capability, caps_claims in by_cap.items():
            # conflict: same capability opposing qualitative spans (marketing vs caution)
            texts = " ".join((c.get("raw_span") or "").lower() for c in caps_claims)
            if ("not" in texts or "fail" in texts or "limited" in texts) and (
                "improve" in texts or "sota" in texts or "outperform" in texts
            ):
                conflicts.append(
                    {
                        "conflict_id": new_id("conf"),
                        "cluster_id": cluster["cluster_id"],
                        "capability_category": capability,
                        "status": "CONFLICTING_EVIDENCE",
                        "claim_ids": [c["claim_id"] for c in caps_claims],
                        "notes": "Positive performance language co-occurs with limitation/failure language",
                    }
                )

            best = max(caps_claims, key=lambda c: float(c.get("confidence") or 0))
            has_number = best.get("value") is not None
            has_secondary = bool(cluster.get("secondary_evidence_ids"))
            conf_score = float(best.get("confidence") or 0.5)
            if has_secondary:
                conf_score = min(1.0, conf_score + 0.1)
            if has_number:
                conf_score = min(1.0, conf_score + 0.1)

            old_state = best.get("comparison_baseline") or "UNKNOWN_PRIOR"
            if best.get("value"):
                new_state = f"{best.get('value')} {best.get('unit') or ''}".strip()
            else:
                new_state = best.get("raw_span") or "IMPROVED_OR_PRESENT"

            commercial = _commercial_signal(best["claim_type"], capability)
            events.append(
                {
                    "capability_event_id": new_id("cap"),
                    "event_name": cluster.get("canonical_title"),
                    "organization": cluster.get("organization"),
                    "model_or_product": None,
                    "capability_category": capability,
                    "old_state": old_state,
                    "new_state": new_state,
                    "delta_type": best["claim_type"],
                    "delta_value": best.get("value"),
                    "delta_unit": best.get("unit"),
                    "cost_delta": best.get("value") if best["claim_type"] == "COST_REDUCTION" else None,
                    "speed_delta": best.get("value") if best["claim_type"] == "SPEED_IMPROVEMENT" else None,
                    "quality_delta": best.get("value") if best["claim_type"] == "QUALITY_IMPROVEMENT" else None,
                    "reliability_delta": None,
                    "availability": "API" if capability == "API_AVAILABILITY" else None,
                    "open_source": capability == "OPEN_WEIGHTS",
                    "api_available": capability == "API_AVAILABILITY",
                    "release_date": cluster.get("published_at"),
                    "observed_at": utc_now(),
                    "published_at": cluster.get("published_at"),
                    "evidence_ids": cluster.get("evidence_ids"),
                    "claim_ids": [c["claim_id"] for c in caps_claims],
                    "cluster_id": cluster["cluster_id"],
                    "confidence": _confidence_label(conf_score, has_secondary, has_number),
                    "confidence_score": round(conf_score, 3),
                    "commercial_relevance": commercial,
                    "commercial_threshold_signal": commercial.get("signal"),
                    "notes": best.get("raw_span"),
                    "lineage_id": cluster.get("lineage_id"),
                    "decision_source": "AGENT_DECISION",
                }
            )

    return events, no_delta, conflicts
