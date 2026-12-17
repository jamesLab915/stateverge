"""Continuity engine — protect route-critical segments."""

from __future__ import annotations

from typing import Any

PROTECT_KEYWORDS = (
    "bridge", "tunnel", "highway", "entrance", "exit", "intersection",
    "borough", "landmark", "destination", "skyline", "waterfront",
)


def _is_transition(seg: dict[str, Any], prev: dict[str, Any] | None, nxt: dict[str, Any] | None) -> bool:
    if prev and (prev.get("borough") or "") and (seg.get("borough") or "") and prev.get("borough") != seg.get("borough"):
        return True
    if nxt and (seg.get("borough") or "") and (nxt.get("borough") or "") and seg.get("borough") != nxt.get("borough"):
        return True
    if prev and (prev.get("route") or "") and (seg.get("route") or "") and prev.get("route") != seg.get("route"):
        return True
    if prev and (prev.get("landmarks") or "") and (seg.get("landmarks") or "") and prev.get("landmarks") != seg.get("landmarks"):
        # landmark appears / changes
        return True
    if seg.get("bridge") or seg.get("tunnel"):
        return True
    st = str(seg.get("scene_type") or "").lower()
    return any(k in st for k in ("bridge", "tunnel", "intersection"))


def continuity_score(
    seg: dict[str, Any],
    *,
    prev: dict[str, Any] | None = None,
    nxt: dict[str, Any] | None = None,
    geo_conf: float = 0.0,
) -> dict[str, Any]:
    score = 55.0  # chronological journey default
    reasons: list[str] = []
    protected = False

    if prev is not None or nxt is not None:
        score += 8.0
        reasons.append("has_neighbors")

    if _is_transition(seg, prev, nxt):
        score += 30.0
        protected = True
        reasons.append("route_or_borough_transition")
    st = str(seg.get("scene_type") or "").lower()
    for kw in ("bridge", "tunnel", "landmark", "skyline"):
        if (
            kw in st
            or kw in str(seg.get("landmarks") or "").lower()
            or (kw == "bridge" and seg.get("bridge"))
            or (kw == "tunnel" and seg.get("tunnel"))
        ):
            score += 15.0
            protected = True
            reasons.append(f"protect_{kw}")
            break
    if seg.get("route") and float(seg.get("geo_confidence") or 0) >= 0.5:
        score += 8.0
        reasons.append(f"route:{seg.get('route')}")
    if geo_conf >= 0.65 and (seg.get("borough") or seg.get("route") or seg.get("location")):
        score += 10.0
        reasons.append("geo_anchor")
    # neighbor dependency: mid-quality but needed between two highs
    if prev and nxt:
        if float(prev.get("interest_score") or 0) >= 70 and float(nxt.get("interest_score") or 0) >= 70:
            score += 20.0
            protected = True
            reasons.append("bridge_between_highlights")

    score = max(0.0, min(100.0, score))
    return {
        "continuity_score": round(score, 2),
        "continuity_protected": protected and score >= 80,
        "continuity_reasons": reasons,
    }


def apply_continuity_protection(segments: list[dict[str, Any]], *, protect_min: float = 80.0) -> list[dict[str, Any]]:
    """Second pass: mark CONTINUITY_PROTECTED / force KEEP or SHORTEN."""
    out = []
    for i, seg in enumerate(segments):
        prev = segments[i - 1] if i > 0 else None
        nxt = segments[i + 1] if i + 1 < len(segments) else None
        c = continuity_score(seg, prev=prev, nxt=nxt, geo_conf=float(seg.get("geo_confidence") or 0))
        s = dict(seg)
        s.update(c)
        if c["continuity_protected"]:
            s["decision"] = "PROTECTED"
            reasons = list(s.get("reasons") or [])
            reasons.append("CONTINUITY_PROTECTED")
            if float(s.get("edit_score") or 0) < 55:
                reasons.append(f"score_{s.get('edit_score')} but continuity_{c['continuity_score']}")
            s["reasons"] = reasons
        out.append(s)
    return out
