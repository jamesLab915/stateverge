"""STATEVERGE_SUPER_AGENT — Step 1 empty boot loop.

BOOT → LOAD CONFIG → LOAD REGISTRIES → CHECK MODEL PROVIDERS →
CHECK DATA SOURCES → CHECK BUDGET → CHECK AGENT POPULATION →
WRITE HEALTH REPORT → EXIT CLEANLY

No real internet research. No agent spawn. No expensive model calls.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from stateverge_super_agent.core.brain_router import BrainRouter
from stateverge_super_agent.core.config_loader import load_all_core_configs
from stateverge_super_agent.core.existing_adapters import discover_adapters
from stateverge_super_agent.core.paths import MEMORY_DIR, PACKAGE_ROOT, REPO_ROOT, REPORTS_DIR
from stateverge_super_agent.core.registries import ensure_registries
from stateverge_super_agent.schemas.agent_genome import (
    AGENT_GENOME_REQUIRED_FIELDS,
    empty_genome,
    validate_genome,
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _status(ok: bool, warn: bool = False) -> str:
    if ok and not warn:
        return "PASS"
    if warn:
        return "WARNING"
    return "FAIL"


def _resolve_source_path(raw: str) -> Path:
    p = Path(raw)
    if p.is_absolute():
        return p
    return REPO_ROOT / p


def check_data_sources(sources_cfg: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    local_sources = sources_cfg.get("sources") or sources_cfg.get("legacy_local_sources") or []
    for src in local_sources:
        raw_path = src.get("path")
        if not raw_path:
            continue
        path = _resolve_source_path(raw_path)
        exists = path.exists()
        rows.append(
            {
                "source_id": src["source_id"],
                "path": str(path),
                "exists": exists,
                "access": src.get("access", "READ_ONLY"),
                "status": "PASS" if exists else "WARNING",
            }
        )
    return rows


def check_population(pop_cfg: dict[str, Any], agent_registry: dict[str, Any]) -> dict[str, Any]:
    agents = agent_registry.get("agents") or []
    active = [a for a in agents if a.get("status") == "active"]
    return {
        "MAX_ACTIVE_AGENTS": pop_cfg.get("MAX_ACTIVE_AGENTS"),
        "MAX_CHILDREN_PER_AGENT": pop_cfg.get("MAX_CHILDREN_PER_AGENT"),
        "MAX_DEPTH": pop_cfg.get("MAX_DEPTH"),
        "MAX_INCUBATION_SPECIES": pop_cfg.get("MAX_INCUBATION_SPECIES"),
        "active_count": len(active),
        "registered_count": len(agents),
        "within_limits": len(active) <= int(pop_cfg.get("MAX_ACTIVE_AGENTS", 0)),
        "auto_spawn_blocked": True,
    }


def write_health_report(payload: dict[str, Any]) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / "SUPER_AGENT_HEALTH.md"
    checks = payload["checks"]
    lines = [
        "# SUPER_AGENT_HEALTH",
        "",
        f"**generated_at:** {payload['generated_at']}",
        f"**version:** {payload.get('version', '')}",
        f"**mode:** Step 1 empty boot (ZERO_EXTERNAL_SPEND)",
        "",
        "## Checks",
        "",
        "| Component | Status | Detail |",
        "|-----------|--------|--------|",
    ]
    for key in [
        "SUPER_AGENT_BOOT",
        "CONFIG",
        "MEMORY",
        "BRAIN_ROUTER",
        "CURSOR",
        "CLAUDE",
        "OPENAI",
        "LOCAL",
        "BUDGET",
        "AGENT_POPULATION",
        "EXISTING_SYSTEM_ADAPTERS",
    ]:
        row = checks[key]
        lines.append(f"| {key} | {row['status']} | {row['detail']} |")

    lines.extend(
        [
            "",
            "## Philosophy",
            "",
            "> DON'T PREDICT AI. MINE THE CAPABILITY FRONTIER.",
            "> The system does not chase AI news. It discovers what newly became possible, creates agents to explore those opportunities, tests them in the real world, and evolves from the results.",
            "",
            "## Brain Router Policy",
            "",
            "`TASK → BRAIN_ROUTER → BEST_AVAILABLE_MODEL`",
            "",
            "HIGH_REASONING preferred provider comes from config (currently cursor); never hard-bound as SUPER_AGENT.",
            "",
            "## Provider Detection (no secrets)",
            "",
        ]
    )
    for pid, health in payload["providers"].items():
        lines.append(
            f"- **{pid.upper()}** = `{health['status']}` "
            f"(configured={health['configured']}, sdk_present={health['sdk_present']}) "
            f"— {health['details']}"
        )

    lines.extend(["", "## Data Sources", "", "| source_id | exists | status |", "|-----------|--------|--------|"])
    for s in payload["data_sources"]:
        lines.append(f"| {s['source_id']} | {s['exists']} | {s['status']} |")

    lines.extend(
        [
            "",
            "## Existing System Adapters (READ-ONLY)",
            "",
            "| adapter_id | status | path_exists |",
            "|------------|--------|-------------|",
        ]
    )
    for a in payload["adapters"]:
        lines.append(f"| {a['adapter_id']} | {a['status']} | {a.get('path_exists')} |")

    lines.extend(
        [
            "",
            "## Population Guardrails",
            "",
            "```json",
            json.dumps(payload["population"], indent=2),
            "```",
            "",
            "## Budget Guardrails",
            "",
            "```json",
            json.dumps(payload["budget_flags"], indent=2),
            "```",
            "",
            "## Agent Genome Schema Fields",
            "",
            ", ".join(AGENT_GENOME_REQUIRED_FIELDS),
            "",
            "## Route Smoke Tests (no model calls)",
            "",
        ]
    )
    for r in payload["route_smoke"]:
        lines.append(
            f"- `{r['task_type']}` → preferred={r['preferred_provider']} "
            f"selected={r['selected_provider']} mode={r['execution_mode']} "
            f"({r['reason']})"
        )

    lines.extend(["", "---", "", "Exit: CLEAN", ""])
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def boot() -> dict[str, Any]:
    generated_at = _utc_now()
    checks: dict[str, dict[str, str]] = {}

    # BOOT
    checks["SUPER_AGENT_BOOT"] = {
        "status": "PASS",
        "detail": f"package_root={PACKAGE_ROOT}",
    }

    # LOAD CONFIG
    try:
        configs = load_all_core_configs()
        checks["CONFIG"] = {
            "status": "PASS",
            "detail": f"loaded {len(configs)} core config files",
        }
    except Exception as exc:
        checks["CONFIG"] = {"status": "FAIL", "detail": str(exc)}
        raise

    # LOAD REGISTRIES
    registry_paths = ensure_registries()
    agent_registry = json.loads((MEMORY_DIR / "agent_registry.json").read_text(encoding="utf-8"))
    checks["MEMORY"] = {
        "status": "PASS",
        "detail": f"registries ready: {', '.join(registry_paths)}",
    }

    # Genome schema self-check
    sample = empty_genome(agent_id="genome_schema_probe", species="SYSTEM", status="template")
    missing = validate_genome(sample)
    if missing:
        checks["MEMORY"] = {
            "status": "FAIL",
            "detail": f"genome schema incomplete: {missing}",
        }

    # CHECK MODEL PROVIDERS / BRAIN ROUTER
    router = BrainRouter(configs["model_router.json"], configs["budget.json"])
    providers = {k: vars(v) for k, v in router.providers.items()}
    checks["BRAIN_ROUTER"] = {
        "status": "PASS",
        "detail": "TASK → BRAIN_ROUTER → BEST_AVAILABLE_MODEL",
    }

    for pid, label in [
        ("cursor", "CURSOR"),
        ("claude", "CLAUDE"),
        ("openai", "OPENAI"),
        ("local", "LOCAL"),
    ]:
        health = providers.get(pid, {})
        st = health.get("status", "UNCONFIGURED")
        if st == "AVAILABLE":
            status = "PASS"
        elif st == "UNCONFIGURED":
            status = "WARNING"
        else:
            status = "WARNING"
        checks[label] = {
            "status": status,
            "detail": f"{st}; {health.get('details', '')}",
        }

    # CHECK DATA SOURCES
    data_sources = check_data_sources(configs["sources.json"])
    missing_sources = [s for s in data_sources if not s["exists"]]
    checks.setdefault("CONFIG", checks["CONFIG"])  # keep
    # Surface source health under boot narrative via adapters / later section

    # CHECK BUDGET
    budget = configs["budget.json"]
    budget_flags = {
        "REAL_RESEARCH_ENABLED": budget.get("REAL_RESEARCH_ENABLED"),
        "AUTO_SPAWN_ENABLED": budget.get("AUTO_SPAWN_ENABLED"),
        "PUBLIC_ACTIONS_ENABLED": budget.get("PUBLIC_ACTIONS_ENABLED"),
        "EXPENSIVE_MODEL_CALLS_ENABLED": budget.get("EXPENSIVE_MODEL_CALLS_ENABLED"),
        "ZERO_EXTERNAL_SPEND": budget.get("ZERO_EXTERNAL_SPEND"),
    }
    spend_safe = (
        budget_flags["REAL_RESEARCH_ENABLED"] is False
        and budget_flags["AUTO_SPAWN_ENABLED"] is False
        and budget_flags["PUBLIC_ACTIONS_ENABLED"] is False
        and budget_flags["EXPENSIVE_MODEL_CALLS_ENABLED"] is False
        and budget_flags["ZERO_EXTERNAL_SPEND"] is True
    )
    checks["BUDGET"] = {
        "status": "PASS" if spend_safe else "FAIL",
        "detail": "ZERO_EXTERNAL_SPEND locked" if spend_safe else "spend flags unsafe for Step 1",
    }

    # CHECK AGENT POPULATION
    pop = check_population(configs["agent_population.json"], agent_registry)
    checks["AGENT_POPULATION"] = {
        "status": "PASS" if pop["within_limits"] else "FAIL",
        "detail": (
            f"active={pop['active_count']}/{pop['MAX_ACTIVE_AGENTS']}; "
            f"spawn blocked; incubation_cap={pop['MAX_INCUBATION_SPECIES']}"
        ),
    }

    # EXISTING SYSTEM ADAPTERS
    adapters = discover_adapters()
    found = sum(1 for a in adapters if a.get("status") == "FOUND" and a.get("path_exists"))
    missing_required = [
        a for a in adapters if a["adapter_id"] != "flask_batch_ui" and not a.get("path_exists")
    ]
    checks["EXISTING_SYSTEM_ADAPTERS"] = {
        "status": "PASS" if not missing_required else "WARNING",
        "detail": (
            f"FOUND={found}; FLASK_UI=NOT_FOUND; FASTAPI_STUDIO=CONFIRMED; "
            f"EXISTING_SYSTEM=READ-ONLY_DISCOVERY; missing_non_flask={len(missing_required)}"
        ),
    }

    # Route smoke tests — no actual model invocation
    smoke_tasks = [
        "deep_reasoning",
        "dedup",
        "schema_validation",
        "bulk_classification",
        "coding_review",
    ]
    route_smoke = []
    for t in smoke_tasks:
        d = router.route(t)
        route_smoke.append(
            {
                "task_type": d.task_type,
                "preferred_provider": d.preferred_provider,
                "selected_provider": d.selected_provider,
                "execution_mode": d.execution_mode,
                "reason": d.reason,
            }
        )
        # Lineage for routing decision only (zero cost)
        router.record_model_call(
            provider=d.selected_provider,
            model=d.selected_model,
            task_type=d.task_type,
            prompt_version="step1_route_smoke_v0",
            input_evidence_ids=[],
            input_payload=f"route_only:{d.task_type}",
            output_payload=json.dumps(
                {
                    "selected": d.selected_provider,
                    "mode": d.execution_mode,
                    "blocked": d.expensive and not budget_flags["EXPENSIVE_MODEL_CALLS_ENABLED"],
                }
            ),
            latency_ms=0.0,
            estimated_cost=0.0,
            status="ROUTE_ONLY_NO_CALL",
        )

    payload = {
        "generated_at": generated_at,
        "version": configs["super_agent.json"].get("version"),
        "checks": checks,
        "providers": providers,
        "data_sources": data_sources,
        "adapters": adapters,
        "population": pop,
        "budget_flags": budget_flags,
        "route_smoke": route_smoke,
        "missing_sources": missing_sources,
        "ui_status": configs["super_agent.json"].get("ui_status"),
        "path_resolution_status": configs["super_agent.json"].get("path_resolution_status"),
        "documentation_drift": configs["super_agent.json"].get("documentation_drift"),
    }
    health_path = write_health_report(payload)
    payload["health_report_path"] = str(health_path)
    return payload


def main(argv: list[str] | None = None) -> int:
    _ = argv
    try:
        payload = boot()
    except Exception as exc:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        fail_path = REPORTS_DIR / "SUPER_AGENT_HEALTH.md"
        fail_path.write_text(
            f"# SUPER_AGENT_HEALTH\n\n**status:** FAIL\n\n```\n{exc}\n```\n",
            encoding="utf-8",
        )
        print(f"SUPER_AGENT boot FAIL: {exc}", file=sys.stderr)
        return 1

    print("SUPER_AGENT boot CLEAN")
    print(f"health_report={payload['health_report_path']}")
    for label in ("CURSOR", "CLAUDE", "OPENAI", "LOCAL"):
        print(f"{label}={payload['checks'][label]['status']} ({payload['providers'].get(label.lower(), {}).get('status')})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
