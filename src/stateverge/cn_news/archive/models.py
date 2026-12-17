"""Controlled vocabularies — enforced in code, not left to model discretion."""
from __future__ import annotations

CLAIM_TYPES = frozenset({
    "PROMISE", "PREDICTION", "POLICY_POSITION", "FACTUAL_CLAIM", "DENIAL",
    "ACCUSATION", "CAMPAIGN_STATEMENT", "INTERVIEW_STATEMENT",
    "PRESS_CONFERENCE", "SOCIAL_MEDIA_POST", "OFFICIAL_STATEMENT",
})

# LIAR / LIE / DISHONEST are not in this set on purpose — rule 5/13: the model
# is never allowed to output them. The only route to a "someone lied" framing
# is quoting a named third-party fact-checker's own verdict verbatim.
COMPARISON_STATUS = frozenset({
    "CONSISTENT", "POSITION_CHANGED", "APPARENT_CONTRADICTION",
    "CONTEXT_CHANGED", "INSUFFICIENT_EVIDENCE",
})

SOURCE_TIER = frozenset({"SOURCE_A", "SOURCE_B", "SOURCE_C", "SOURCE_D", "SOURCE_E"})

COPYRIGHT_TYPES = frozenset({
    "US_GOVERNMENT_WORK", "LICENSED", "FAIR_USE_COMMENTARY", "UNKNOWN",
})

BANNED_OUTPUT_TERMS = ("撒谎", "骗子", "LIAR", "LIE", "DISHONEST", "骗了")


def is_valid_claim_type(v: str) -> bool:
    return v in CLAIM_TYPES


def is_valid_comparison_status(v: str) -> bool:
    return v in COMPARISON_STATUS


def contains_banned_verdict_language(text: str, *, has_named_fact_checker: bool) -> bool:
    """True if text uses liar/lie language without attributing it to a named
    third-party fact-checker (rule 5: 'FactCheck.org 将该说法评为...' is fine,
    Stateverge itself declaring it is not)."""
    if has_named_fact_checker:
        return False
    return any(term in (text or "") for term in BANNED_OUTPUT_TERMS)
