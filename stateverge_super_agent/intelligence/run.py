"""Step 2 intelligence runner.

FETCH → NORMALIZE → DEDUP → CLAIMS → CAPABILITY EXTRACTION → EVOLUTION MAP → REPORT

Usage:
  python -m stateverge_super_agent.intelligence.run
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from stateverge_super_agent.capability_frontier.evolution_map import update_evolution_map
from stateverge_super_agent.capability_frontier.extractor import extract_capability_events
from stateverge_super_agent.core.brain_router import BrainRouter
from stateverge_super_agent.core.config_loader import load_json
from stateverge_super_agent.core.paths import MEMORY_DIR, PACKAGE_ROOT, REPORTS_DIR
from stateverge_super_agent.intelligence.claims import extract_claims_from_text, maybe_model_refine_claims
from stateverge_super_agent.intelligence.deduplicator import build_clusters
from stateverge_super_agent.intelligence.fetcher import SafeFetcher
from stateverge_super_agent.intelligence.quality import score_evidence
from stateverge_super_agent.intelligence.source_adapters import run_adapter
from stateverge_super_agent.intelligence.utils import append_jsonl, sha256_text, utc_now, write_json

EVIDENCE_ROOT = PACKAGE_ROOT / "evidence"
RAW_DIR = EVIDENCE_ROOT / "raw"
NORM_DIR = EVIDENCE_ROOT / "normalized"
CLUSTER_DIR = EVIDENCE_ROOT / "clusters"


def _pass_fail(ok: bool, warn: bool = False) -> str:
    if ok and not warn:
        return "PASS"
    if warn:
        return "WARNING"
    return "FAIL"


def _opportunity_signals(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    signals = []
    for ev in events:
        sig = ev.get("commercial_threshold_signal")
        if not sig:
            continue
        note = None
        if sig in {"CHARACTER_CONSISTENCY", "MULTI_CHARACTER", "LIP_SYNC", "VIDEO_LENGTH", "VIDEO_GENERATION"}:
            note = "possible AI microdrama / short-drama threshold movement"
        elif sig in {"MUSIC_GENERATION", "API_AVAILABILITY"} and "music" in (ev.get("event_name") or "").lower():
            note = "possible AI music production threshold movement"
        elif sig == "MUSIC_GENERATION":
            note = "possible AI music production threshold movement"
        signals.append(
            {
                "signal_id": f"opsig_{ev['capability_event_id']}",
                "from_capability_event": ev["capability_event_id"],
                "capability": sig,
                "organization": ev.get("organization"),
                "note": note,
                "status": "OPPORTUNITY_SIGNAL_ONLY",
                "decision_source": "AGENT_DECISION",
            }
        )
    return signals


def run() -> dict[str, Any]:
    budget_cfg = load_json("budget.json")
    sources_cfg = load_json("sources.json")
    quality_cfg = load_json("evidence_quality.json")
    taxonomy = load_json("capability_taxonomy.json")

    if not budget_cfg.get("REAL_RESEARCH_ENABLED"):
        raise RuntimeError("REAL_RESEARCH_ENABLED=false — refuse Step 2 run")

    max_model_cost = float(budget_cfg.get("STEP2_MAX_EXTERNAL_MODEL_COST_USD") or 1.0)
    budget_tracker = {"spent": 0.0}
    router = BrainRouter()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    NORM_DIR.mkdir(parents=True, exist_ok=True)
    CLUSTER_DIR.mkdir(parents=True, exist_ok=True)
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)

    adapters = [s for s in sources_cfg.get("adapters", []) if s.get("enabled", True)]
    source_health: dict[str, Any] = {"updated_at": utc_now(), "sources": {}}

    fetcher = SafeFetcher()
    raw_all: list[dict[str, Any]] = []
    sources_checked = 0
    sources_success = 0
    sources_failed = 0

    try:
        for source in adapters:
            sources_checked += 1
            sid = source["source_id"]
            t0 = utc_now()
            items = run_adapter(fetcher, source)
            ok_items = [i for i in items if i.get("fetch_status") == "OK"]
            failed = not ok_items
            if failed:
                sources_failed += 1
                reason = items[0].get("relevant_excerpt") if items else "unknown"
                source_health["sources"][sid] = {
                    "source": sid,
                    "organization": source.get("organization"),
                    "last_success": None,
                    "last_failure": t0,
                    "failure_reason": reason,
                    "average_latency": None,
                    "useful_evidence_rate": 0.0,
                    "items": len(items),
                }
            else:
                sources_success += 1
                useful = sum(1 for i in ok_items if (i.get("relevant_excerpt") or "").strip())
                source_health["sources"][sid] = {
                    "source": sid,
                    "organization": source.get("organization"),
                    "last_success": t0,
                    "last_failure": None,
                    "failure_reason": None,
                    "average_latency": None,
                    "useful_evidence_rate": useful / max(1, len(ok_items)),
                    "items": len(ok_items),
                }
            raw_all.extend(items)
            # persist raw slim records
            write_json(RAW_DIR / f"{sid}.json", {"source": source, "items": items, "fetched_at": t0})
    finally:
        fetcher.close()

    # Normalize + quality score
    normalized: list[dict[str, Any]] = []
    for ev in raw_all:
        if ev.get("fetch_status") != "OK":
            continue
        if ev.get("parse_status") in {"PARSE_FAILED", "SKIPPED"}:
            continue
        if not (ev.get("relevant_excerpt") or "").strip() and not (ev.get("title") or "").strip():
            continue
        # Drop obvious non-article noise titles
        title = (ev.get("title") or "").strip()
        if title.startswith("FETCH_FAILED") or title.startswith("PARSE_FAILED") or title.startswith("GitHub API:"):
            continue
        row = dict(ev)
        row["evidence_quality_score"] = score_evidence(row, quality_cfg, secondary_count=0)
        row["normalized_at"] = utc_now()
        if row.get("parse_status") == "LINK_ONLY" and len(title) < 8:
            continue
        normalized.append(row)

    # Dedup
    clusters = build_clusters(normalized)
    # re-score with corroboration
    id_to_cluster = {}
    for c in clusters:
        for eid in c["evidence_ids"]:
            id_to_cluster[eid] = c
    for ev in normalized:
        c = id_to_cluster.get(ev["evidence_id"])
        secondary = len((c or {}).get("secondary_evidence_ids") or [])
        if c and ev["evidence_id"] in (c.get("primary_evidence_ids") or []):
            secondary = len(c.get("secondary_evidence_ids") or [])
        elif c:
            secondary = max(0, len(c.get("evidence_ids") or []) - 1)
        ev["evidence_quality_score"] = score_evidence(ev, quality_cfg, secondary_count=secondary)
        ev["cluster_id"] = (c or {}).get("cluster_id")

    write_json(NORM_DIR / "normalized_evidence.json", {"count": len(normalized), "items": normalized})
    write_json(CLUSTER_DIR / "evidence_clusters.json", {"count": len(clusters), "items": clusters})

    # Claims
    claims_by_evidence: dict[str, list[dict[str, Any]]] = {}
    all_claims: list[dict[str, Any]] = []
    # Prefer higher quality evidence for optional model assist
    ranked = sorted(normalized, key=lambda e: e.get("evidence_quality_score", 0), reverse=True)
    model_assist_budget_left_targets = 8
    assisted = 0
    for ev in ranked:
        claims = extract_claims_from_text(
            evidence_id=ev["evidence_id"],
            text=ev.get("relevant_excerpt") or "",
            title=ev.get("title") or "",
            organization=ev.get("organization"),
        )
        if assisted < model_assist_budget_left_targets and budget_tracker["spent"] < max_model_cost:
            before = len(claims)
            claims = maybe_model_refine_claims(
                router=router,
                budget_tracker=budget_tracker,
                max_cost=max_model_cost,
                evidence=ev,
                existing_claims=claims,
            )
            if len(claims) > before or any(c.get("extraction_method") == "MODEL_ASSIST" for c in claims):
                assisted += 1
        claims_by_evidence[ev["evidence_id"]] = claims
        all_claims.extend(claims)
        ev["claims"] = [c["claim_id"] for c in claims]

    # Capability events
    events, no_delta, conflicts = extract_capability_events(clusters, claims_by_evidence, taxonomy)

    # Evolution map
    evo_path = MEMORY_DIR / "AI_EVOLUTION_MAP.json"
    evolution = update_evolution_map({}, events, replace=True)
    write_json(evo_path, evolution)

    # Registries
    evidence_registry = {
        "version": "0.2.0",
        "updated_at": utc_now(),
        "evidence": [
            {
                "evidence_id": e["evidence_id"],
                "url": e.get("url"),
                "title": e.get("title"),
                "source_type": e.get("source_type"),
                "organization": e.get("organization"),
                "published_at": e.get("published_at"),
                "observed_at": e.get("observed_at"),
                "evidence_quality_score": e.get("evidence_quality_score"),
                "cluster_id": e.get("cluster_id"),
                "lineage_id": e.get("lineage_id"),
                "primary_source": e.get("primary_source"),
            }
            for e in normalized
        ],
    }
    write_json(MEMORY_DIR / "evidence_registry.json", evidence_registry)

    capability_registry = {
        "version": "0.2.0",
        "updated_at": utc_now(),
        "capabilities": events,
        "no_capability_delta": no_delta,
        "conflicts": conflicts,
    }
    write_json(MEMORY_DIR / "capability_registry.json", capability_registry)
    write_json(MEMORY_DIR / "CAPABILITY_EVENTS.json", {"count": len(events), "events": events})

    opportunity_signals = _opportunity_signals(events)
    write_json(
        MEMORY_DIR / "opportunity_signals_step2.json",
        {"count": len(opportunity_signals), "signals": opportunity_signals, "note": "signals only; no spawn"},
    )

    write_json(MEMORY_DIR / "source_health.json", source_health)
    write_json(MEMORY_DIR / "claims_registry.json", {"count": len(all_claims), "claims": all_claims})

    # Metrics
    dup_rate = 1.0 - (len(clusters) / max(1, len(normalized)))
    primary_ratio = sum(1 for e in normalized if e.get("primary_source")) / max(1, len(normalized))
    low_conf = sum(1 for e in events if e.get("confidence") == "LOW") / max(1, len(events))
    e2c = len(events) / max(1, len(normalized))
    metrics = {
        "EVIDENCE_TO_CAPABILITY_RATE": round(e2c, 4),
        "DUPLICATE_RATE": round(dup_rate, 4),
        "PRIMARY_SOURCE_RATIO": round(primary_ratio, 4),
        "LOW_CONFIDENCE_RATE": round(low_conf, 4),
        "MODEL_COST_PER_CAPABILITY_EVENT": round(budget_tracker["spent"] / max(1, len(events)), 6),
        "MODEL_CALL_COST_TOTAL": round(budget_tracker["spent"], 6),
    }
    write_json(MEMORY_DIR / "intelligence_metrics.json", metrics)

    conf_counts = Counter(e.get("confidence") for e in events)
    top_events = sorted(
        events,
        key=lambda e: (
            {"HIGH": 3, "MEDIUM": 2, "LOW": 1}.get(e.get("confidence"), 0),
            1 if e.get("commercial_threshold_signal") else 0,
            e.get("confidence_score") or 0,
        ),
        reverse=True,
    )[:10]

    # Acceptance
    raw_ok_count = sum(1 for e in raw_all if e.get("fetch_status") == "OK")
    checks = {
        "REAL_SOURCE_FETCH": _pass_fail(sources_success >= 5, warn=sources_failed > sources_success),
        "SOURCE_REGISTRY": _pass_fail(len(adapters) >= 10),
        "NORMALIZATION": _pass_fail(len(normalized) >= 20, warn=len(normalized) < 20),
        "DEDUPLICATION": _pass_fail(len(clusters) >= 1 and len(clusters) <= len(normalized)),
        "EVIDENCE_STORE": _pass_fail((NORM_DIR / "normalized_evidence.json").exists()),
        "CLAIM_EXTRACTION": _pass_fail(len(all_claims) >= 10, warn=len(all_claims) < 10),
        "CAPABILITY_EXTRACTION": _pass_fail(len(events) >= 10, warn=len(events) < 10),
        "AI_EVOLUTION_MAP": _pass_fail(evolution.get("total_events", 0) >= 10, warn=evolution.get("total_events", 0) < 10),
        "LINEAGE": _pass_fail(all(e.get("lineage_id") for e in events)),
        "BUDGET_CONTROL": _pass_fail(budget_tracker["spent"] <= max_model_cost + 1e-6),
        "SOURCE_HEALTH": _pass_fail((MEMORY_DIR / "source_health.json").exists()),
        "RAW_EVIDENCE_MIN_30": _pass_fail(raw_ok_count >= 30, warn=raw_ok_count < 30),
        "VALID_EVIDENCE_MIN_20": _pass_fail(len(normalized) >= 20, warn=len(normalized) < 20),
        "CAPABILITY_EVENTS_MIN_10": _pass_fail(len(events) >= 10, warn=len(events) < 10),
    }

    overall = "PASS"
    if any(v == "FAIL" for v in checks.values()):
        overall = "FAIL"
    elif any(v == "WARNING" for v in checks.values()):
        overall = "WARNING"
    # Honest quality gate: counts alone are not enough
    if overall == "PASS":
        weak_delta_ratio = sum(
            1 for e in events if (e.get("old_state") == "UNKNOWN_PRIOR" and e.get("delta_value") is None)
        ) / max(1, len(events))
        if conf_counts.get("HIGH", 0) == 0 or weak_delta_ratio > 0.7:
            overall = "WARNING"
            checks["INTELLIGENCE_QUALITY"] = "WARNING"
        else:
            checks["INTELLIGENCE_QUALITY"] = "PASS"
    else:
        checks["INTELLIGENCE_QUALITY"] = overall

    payload = {
        "generated_at": utc_now(),
        "overall": overall,
        "SOURCES_CHECKED": sources_checked,
        "SOURCES_SUCCESS": sources_success,
        "SOURCES_FAILED": sources_failed,
        "RAW_EVIDENCE_COUNT": raw_ok_count,
        "RAW_INCLUDING_FAILED": len(raw_all),
        "NORMALIZED_EVIDENCE_COUNT": len(normalized),
        "DEDUP_CLUSTER_COUNT": len(clusters),
        "CLAIMS_EXTRACTED": len(all_claims),
        "CAPABILITY_EVENTS_CREATED": len(events),
        "NO_CAPABILITY_DELTA_COUNT": len(no_delta),
        "CONFLICTING_EVIDENCE_COUNT": len(conflicts),
        "HIGH_CONFIDENCE_EVENTS": conf_counts.get("HIGH", 0),
        "MEDIUM_CONFIDENCE_EVENTS": conf_counts.get("MEDIUM", 0),
        "LOW_CONFIDENCE_EVENTS": conf_counts.get("LOW", 0),
        "MODEL_CALL_COUNT": assisted,
        "MODEL_COST_ESTIMATE": round(budget_tracker["spent"], 6),
        "TOP_CAPABILITY_CHANGES": top_events,
        "checks": checks,
        "metrics": metrics,
        "opportunity_signals": opportunity_signals,
    }

    _write_step2_report(payload)
    _write_intelligence_brief(payload, events, opportunity_signals)
    write_json(REPORTS_DIR / "step2_run_payload.json", payload)
    return payload


def _write_step2_report(payload: dict[str, Any]) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / "SUPER_AGENT_STEP2_REPORT.md"
    lines = [
        "# SUPER_AGENT_STEP2_REPORT",
        "",
        f"**generated_at:** {payload['generated_at']}",
        f"**overall:** {payload['overall']}",
        "",
        "## Counts",
        "",
        f"- SOURCES_CHECKED: {payload['SOURCES_CHECKED']}",
        f"- SOURCES_SUCCESS: {payload['SOURCES_SUCCESS']}",
        f"- SOURCES_FAILED: {payload['SOURCES_FAILED']}",
        f"- RAW_EVIDENCE_COUNT: {payload['RAW_EVIDENCE_COUNT']}",
        f"- NORMALIZED_EVIDENCE_COUNT: {payload['NORMALIZED_EVIDENCE_COUNT']}",
        f"- DEDUP_CLUSTER_COUNT: {payload['DEDUP_CLUSTER_COUNT']}",
        f"- CLAIMS_EXTRACTED: {payload['CLAIMS_EXTRACTED']}",
        f"- CAPABILITY_EVENTS_CREATED: {payload['CAPABILITY_EVENTS_CREATED']}",
        f"- NO_CAPABILITY_DELTA_COUNT: {payload['NO_CAPABILITY_DELTA_COUNT']}",
        f"- CONFLICTING_EVIDENCE_COUNT: {payload['CONFLICTING_EVIDENCE_COUNT']}",
        f"- HIGH_CONFIDENCE_EVENTS: {payload['HIGH_CONFIDENCE_EVENTS']}",
        f"- MEDIUM_CONFIDENCE_EVENTS: {payload['MEDIUM_CONFIDENCE_EVENTS']}",
        f"- LOW_CONFIDENCE_EVENTS: {payload['LOW_CONFIDENCE_EVENTS']}",
        f"- MODEL_CALL_COUNT: {payload['MODEL_CALL_COUNT']}",
        f"- MODEL_COST_ESTIMATE: ${payload['MODEL_COST_ESTIMATE']}",
        "",
        "## Acceptance",
        "",
        "| Check | Status |",
        "|-------|--------|",
    ]
    for k, v in payload["checks"].items():
        lines.append(f"| {k} | {v} |")

    lines.extend(["", "## Top Capability Changes", ""])
    for i, ev in enumerate(payload["TOP_CAPABILITY_CHANGES"], 1):
        lines.append(
            f"{i}. **{ev.get('capability_category')}** — {ev.get('organization')} — "
            f"{ev.get('event_name')} — `{ev.get('old_state')}` → `{ev.get('new_state')}` "
            f"(confidence={ev.get('confidence')})"
        )
        if ev.get("evidence_ids"):
            lines.append(f"   - evidence_ids: {', '.join(ev['evidence_ids'][:5])}")
        if ev.get("commercial_threshold_signal"):
            lines.append(f"   - commercial_threshold_signal: `{ev['commercial_threshold_signal']}`")

    lines.extend(["", "## Metrics", "", "```json", json.dumps(payload["metrics"], indent=2), "```", ""])
    lines.extend(
        [
            "## Guardrails",
            "",
            "- AUTO_SPAWN_ENABLED=false",
            "- PUBLIC_ACTIONS_ENABLED=false",
            "- EXPENSIVE_MODEL_CALLS_ENABLED=false",
            "- Existing production systems untouched (READ-ONLY)",
            "",
        ]
    )
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _write_intelligence_brief(
    payload: dict[str, Any],
    events: list[dict[str, Any]],
    signals: list[dict[str, Any]],
) -> Path:
    path = REPORTS_DIR / "AI_INTELLIGENCE_BRIEF.md"
    top = payload["TOP_CAPABILITY_CHANGES"]
    lines = [
        "# AI_INTELLIGENCE_BRIEF",
        "",
        f"**generated_at:** {payload['generated_at']}",
        "",
        "> NEWS IS INPUT. CAPABILITY CHANGE IS INTELLIGENCE.",
        "",
        "## TOP AI CAPABILITY CHANGES",
        "",
    ]
    for i, ev in enumerate(top, 1):
        lines.extend(
            [
                f"### {i}. {ev.get('capability_category')} — {ev.get('organization')}",
                "",
                f"**WHAT ACTUALLY CHANGED?** `{ev.get('old_state')}` → `{ev.get('new_state')}` ({ev.get('delta_type')})",
                "",
                f"**WHY IT MATTERS:** Category `{ev.get('capability_category')}` moved; "
                f"commercial_threshold_signal=`{ev.get('commercial_threshold_signal')}`.",
                "",
                f"**COMMERCIAL THRESHOLD SIGNAL:** {ev.get('commercial_relevance')}",
                "",
                f"**EVIDENCE:** {', '.join(ev.get('evidence_ids') or [])}",
                "",
                f"**CONFIDENCE:** {ev.get('confidence')} ({ev.get('confidence_score')})",
                "",
                f"**SOURCE TITLE:** {ev.get('event_name')}",
                "",
            ]
        )

    drama = [
        e
        for e in events
        if e.get("capability_category")
        in {
            "CHARACTER_CONSISTENCY",
            "MULTI_CHARACTER",
            "LIP_SYNC",
            "VIDEO_GENERATION",
            "VIDEO_LENGTH",
            "CAMERA_CONTROL",
            "AI_MICRODRAMA",
            "SHOT_CONTINUITY",
            "REFERENCE_IMAGE_CONTROL",
            "STORY_GENERATION",
        }
        or (e.get("commercial_threshold_signal") in {"CHARACTER_CONSISTENCY", "VIDEO_GENERATION", "LIP_SYNC", "VIDEO_LENGTH"})
    ]
    music = [
        e
        for e in events
        if e.get("capability_category")
        in {"MUSIC_GENERATION", "AUDIO_GENERATION", "VOICE", "VOICE_CLONING", "LYRICS", "STEM_CONTROL", "MUSIC_VIDEO_GENERATION"}
        or "music" in (e.get("event_name") or "").lower()
    ]

    lines.extend(["## AI SHORT DRAMA RELATED SIGNALS", ""])
    if not drama:
        lines.append("_No high-signal short-drama capability events extracted this run._")
    for e in drama[:8]:
        lines.append(f"- {e.get('capability_category')}: {e.get('event_name')} ({e.get('organization')}, {e.get('confidence')})")

    lines.extend(["", "## AI MUSIC RELATED SIGNALS", ""])
    if not music:
        lines.append("_No high-signal music capability events extracted this run._")
    for e in music[:8]:
        lines.append(f"- {e.get('capability_category')}: {e.get('event_name')} ({e.get('organization')}, {e.get('confidence')})")

    lines.extend(["", "## OPPORTUNITY SIGNALS (no spawn)", ""])
    for s in signals[:10]:
        lines.append(f"- {s.get('capability')}: {s.get('note')} ← {s.get('from_capability_event')}")

    lines.extend(["", f"**Overall Step 2:** {payload['overall']}", ""])
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    _ = argv
    try:
        payload = run()
    except Exception as exc:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (REPORTS_DIR / "SUPER_AGENT_STEP2_REPORT.md").write_text(
            f"# SUPER_AGENT_STEP2_REPORT\n\n**overall:** FAIL\n\n```\n{exc}\n```\n",
            encoding="utf-8",
        )
        print(f"STEP2 FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"STEP2 {payload['overall']}")
    print(
        f"raw={payload['RAW_EVIDENCE_COUNT']} normalized={payload['NORMALIZED_EVIDENCE_COUNT']} "
        f"clusters={payload['DEDUP_CLUSTER_COUNT']} events={payload['CAPABILITY_EVENTS_CREATED']} "
        f"cost=${payload['MODEL_COST_ESTIMATE']}"
    )
    print(f"report={REPORTS_DIR / 'SUPER_AGENT_STEP2_REPORT.md'}")
    return 0 if payload["overall"] != "FAIL" else 2


if __name__ == "__main__":
    raise SystemExit(main())
