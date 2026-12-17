"""Rule-based claim extraction (+ optional cheap model assist)."""

from __future__ import annotations

import json
import re
from typing import Any

from stateverge_super_agent.intelligence.utils import new_id, utc_now

PROMPT_ID = "claim_extraction_rule_first"
PROMPT_VERSION = "v1"

CLAIM_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    ("CONTEXT_EXPANSION", re.compile(r"(\d+(?:\.\d+)?)\s*(k|m|million)?\s*(?:token|context)", re.I), "tokens"),
    ("DURATION_EXPANSION", re.compile(r"(\d+(?:\.\d+)?)\s*(?:second|sec|s|minute|min)\b.*?(?:video|clip|generation)", re.I), "seconds"),
    ("DURATION_EXPANSION", re.compile(r"(?:video|clip).*?(\d+(?:\.\d+)?)\s*(?:second|sec|s|minute|min)\b", re.I), "seconds"),
    ("COST_REDUCTION", re.compile(r"(?:price|cost|pricing).{0,40}(?:reduced|lower|cut|down|decrease|-%|\-\d+%)", re.I), "relative"),
    ("COST_REDUCTION", re.compile(r"(\d+(?:\.\d+)?)\s*%\s*(?:cheaper|lower|reduction|less)", re.I), "percent"),
    ("SPEED_IMPROVEMENT", re.compile(r"(?:faster|latency|throughput|tokens/?s|speed).{0,40}(\d+(?:\.\d+)?)\s*x", re.I), "x"),
    ("QUALITY_IMPROVEMENT", re.compile(r"(?:benchmark|sota|state[- ]of[- ]the[- ]art|improves?|outperforms?)", re.I), "qualitative"),
    ("OPEN_SOURCE_RELEASE", re.compile(r"\b(open[- ]source|open[- ]weight|weights released|released weights|apache[- ]2\.0|mit license)\b", re.I), "flag"),
    ("API_AVAILABILITY", re.compile(r"\b(api(?:\s+access)?|available via api|api generally available|public api)\b", re.I), "flag"),
    ("CHARACTER_CONSISTENCY", re.compile(r"\b(character consistency|consistent character|identity preservation|reference image)\b", re.I), "flag"),
    ("MULTI_CHARACTER", re.compile(r"\b(multi[- ]character|multiple characters|cast of characters)\b", re.I), "flag"),
    ("LIP_SYNC", re.compile(r"\b(lip[- ]?sync|lip sync|mouth sync)\b", re.I), "flag"),
    ("VIDEO_GENERATION", re.compile(r"\b(video generation|text[- ]to[- ]video|image[- ]to[- ]video|gen[- ]?3|sora|kling|runway|luma)\b", re.I), "flag"),
    ("MUSIC_GENERATION", re.compile(r"\b(music generation|text[- ]to[- ]music|ai music|song generation|stems?)\b", re.I), "flag"),
    ("AGENT_AUTONOMY", re.compile(r"\b(agent|tool use|computer use|browser use|multi[- ]agent|autonomous agent)\b", re.I), "flag"),
    ("LONG_CONTEXT", re.compile(r"\b(long context|million[- ]token|1m context|2m context|10m context)\b", re.I), "flag"),
    ("LOCAL_DEPLOYMENT", re.compile(r"\b(on[- ]device|local (?:model|deployment|inference)|edge deployment)\b", re.I), "flag"),
]


def extract_claims_from_text(
    *,
    evidence_id: str,
    text: str,
    title: str = "",
    organization: str | None = None,
) -> list[dict[str, Any]]:
    blob = f"{title}\n{text}"
    claims: list[dict[str, Any]] = []
    seen: set[str] = set()
    for claim_type, pattern, unit in CLAIM_PATTERNS:
        for m in pattern.finditer(blob):
            span = m.group(0).strip()
            key = f"{claim_type}:{span.lower()[:80]}"
            if key in seen:
                continue
            seen.add(key)
            value = None
            if m.lastindex:
                value = m.group(1)
            claims.append(
                {
                    "claim_id": new_id("clm"),
                    "evidence_id": evidence_id,
                    "claim_type": claim_type,
                    "subject": organization or "unknown",
                    "predicate": claim_type.lower(),
                    "value": value,
                    "unit": unit,
                    "comparison_baseline": None,
                    "raw_span": span[:300],
                    "confidence": 0.55 if value else 0.45,
                    "extraction_method": "RULE_BASED",
                    "prompt_id": PROMPT_ID,
                    "prompt_version": PROMPT_VERSION,
                    "created_at": utc_now(),
                }
            )
    # announcement-only fallback
    if not claims and re.search(r"\b(announce|introduc|launch|releas|unveil)\b", blob, re.I):
        claims.append(
            {
                "claim_id": new_id("clm"),
                "evidence_id": evidence_id,
                "claim_type": "ANNOUNCEMENT_ONLY",
                "subject": organization or "unknown",
                "predicate": "announced",
                "value": None,
                "unit": None,
                "comparison_baseline": None,
                "raw_span": (title or blob)[:300],
                "confidence": 0.35,
                "extraction_method": "RULE_BASED",
                "prompt_id": PROMPT_ID,
                "prompt_version": PROMPT_VERSION,
                "created_at": utc_now(),
            }
        )
    return claims


def maybe_model_refine_claims(
    *,
    router,
    budget_tracker: dict[str, float],
    max_cost: float,
    evidence: dict[str, Any],
    existing_claims: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Use cheap OpenAI only when rules found nothing actionable and budget remains."""
    if existing_claims and any(c["claim_type"] != "ANNOUNCEMENT_ONLY" for c in existing_claims):
        return existing_claims
    if budget_tracker.get("spent", 0.0) >= max_cost:
        return existing_claims

    decision = router.route("claim_extraction")
    if not decision.selected_provider or decision.selected_provider == "local":
        return existing_claims

    # Minimal synthesis call
    try:
        from openai import OpenAI

        client = OpenAI()
        excerpt = (evidence.get("relevant_excerpt") or "")[:1800]
        prompt = (
            "Extract concrete AI capability claims as JSON list. "
            "Each item: claim_type, subject, predicate, value, unit, confidence(0-1). "
            "Prefer measurable deltas. If only announcement, return [].\n\n"
            f"TITLE: {evidence.get('title')}\nORG: {evidence.get('organization')}\nTEXT:\n{excerpt}"
        )
        resp = client.chat.completions.create(
            model=decision.selected_model or "gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=400,
        )
        content = resp.choices[0].message.content or "[]"
        est = 0.002
        usage = getattr(resp, "usage", None)
        if usage:
            # rough gpt-4o-mini estimate
            est = (usage.prompt_tokens * 0.15 + usage.completion_tokens * 0.60) / 1_000_000
        budget_tracker["spent"] = budget_tracker.get("spent", 0.0) + est
        router.record_model_call(
            provider=decision.selected_provider,
            model=decision.selected_model,
            task_type="claim_extraction",
            prompt_version=PROMPT_VERSION,
            input_evidence_ids=[evidence["evidence_id"]],
            input_payload=prompt,
            output_payload=content,
            latency_ms=0.0,
            estimated_cost=est,
            status="OK",
        )
        # parse JSON array
        start = content.find("[")
        end = content.rfind("]")
        if start < 0 or end < 0:
            return existing_claims
        parsed = json.loads(content[start : end + 1])
        out = list(existing_claims)
        for item in parsed[:8]:
            out.append(
                {
                    "claim_id": new_id("clm"),
                    "evidence_id": evidence["evidence_id"],
                    "claim_type": item.get("claim_type") or "QUALITY_IMPROVEMENT",
                    "subject": item.get("subject") or evidence.get("organization"),
                    "predicate": item.get("predicate") or "improved",
                    "value": item.get("value"),
                    "unit": item.get("unit"),
                    "comparison_baseline": item.get("comparison_baseline"),
                    "raw_span": str(item)[:300],
                    "confidence": float(item.get("confidence") or 0.5),
                    "extraction_method": "MODEL_ASSIST",
                    "prompt_id": "claim_extraction_openai",
                    "prompt_version": PROMPT_VERSION,
                    "created_at": utc_now(),
                }
            )
        return out
    except Exception:
        return existing_claims
