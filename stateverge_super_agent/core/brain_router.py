"""BRAIN ROUTER — TASK → BEST AVAILABLE MODEL.

Never hardcode SUPER_AGENT = CURSOR or CLAUDE.
HIGH_REASONING preferred provider comes from configs/model_router.json (currently cursor).
Step 1: detect providers and route decisions; do not call expensive models.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from importlib import import_module
from pathlib import Path
from typing import Any

from stateverge_super_agent.core.config_loader import load_json
from stateverge_super_agent.core.paths import MEMORY_DIR, REPO_ROOT

ProviderStatus = str  # AVAILABLE | UNAVAILABLE | UNCONFIGURED


@dataclass
class ProviderHealth:
    provider_id: str
    status: ProviderStatus
    configured: bool
    sdk_present: bool
    details: str = ""


@dataclass
class RouteDecision:
    task_type: str
    preferred_provider: str
    selected_provider: str | None
    selected_model: str | None
    fallback_providers: list[str] = field(default_factory=list)
    execution_mode: str = "MODEL"  # MODEL | RULE_BASED
    decision_source: str = "CONFIG_DEFAULT"
    reason: str = ""
    expensive: bool = False


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _load_dotenv_keys() -> dict[str, bool]:
    """Return whether named keys exist in .env (SET/EMPTY) without exposing values."""
    env_path = REPO_ROOT / ".env"
    found: dict[str, bool] = {}
    if not env_path.exists():
        return found
    for line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, raw = line.split("=", 1)
        name = name.strip()
        val = raw.strip().strip('"').strip("'")
        found[name] = bool(val)
    return found


def _env_key_configured(key: str, dotenv: dict[str, bool]) -> bool:
    if os.environ.get(key, "").strip():
        return True
    return bool(dotenv.get(key))


def _sdk_available(module_name: str | None) -> bool:
    if not module_name:
        return True
    try:
        import_module(module_name)
        return True
    except Exception:
        return False


def detect_providers(router_cfg: dict[str, Any] | None = None) -> dict[str, ProviderHealth]:
    cfg = router_cfg or load_json("model_router.json")
    dotenv = _load_dotenv_keys()
    results: dict[str, ProviderHealth] = {}

    for provider_id, meta in cfg.get("providers", {}).items():
        env_keys = meta.get("env_keys") or []
        configured = any(_env_key_configured(k, dotenv) for k in env_keys)
        sdk_name = meta.get("sdk_module")
        sdk_ok = _sdk_available(sdk_name)

        details_parts: list[str] = []
        status: ProviderStatus

        if provider_id == "local":
            bins = meta.get("detect_binaries") or []
            bin_found = any(shutil.which(b) for b in bins)
            host_configured = configured
            if bin_found or host_configured:
                status = "AVAILABLE" if (bin_found or host_configured) else "UNAVAILABLE"
                # local can be AVAILABLE via binary even without SDK
                if not bin_found and not host_configured:
                    status = "UNCONFIGURED"
                elif bin_found or host_configured:
                    status = "AVAILABLE"
                details_parts.append(f"binary={'found' if bin_found else 'missing'}")
                details_parts.append(f"host_env={'yes' if host_configured else 'no'}")
            else:
                status = "UNCONFIGURED"
                details_parts.append("no ollama binary; no LOCAL_LLM_URL/OLLAMA_HOST")
            configured = bin_found or host_configured
            sdk_ok = True  # local rule-based path does not need SDK
        else:
            if not configured:
                status = "UNCONFIGURED"
                details_parts.append("credential not detected")
            elif not sdk_ok:
                status = "UNAVAILABLE"
                details_parts.append(f"sdk_module={sdk_name} missing")
            else:
                status = "AVAILABLE"
                details_parts.append("credential detected; sdk present")

        results[provider_id] = ProviderHealth(
            provider_id=provider_id,
            status=status,
            configured=configured,
            sdk_present=sdk_ok,
            details="; ".join(details_parts),
        )
    return results


class BrainRouter:
    """Routes task_type → provider/model using config + live availability."""

    def __init__(self, router_cfg: dict[str, Any] | None = None, budget_cfg: dict[str, Any] | None = None):
        self.router_cfg = router_cfg or load_json("model_router.json")
        self.budget_cfg = budget_cfg or load_json("budget.json")
        self.providers = detect_providers(self.router_cfg)
        self._routes = {r["task_type"]: r for r in self.router_cfg.get("task_routes", [])}

    def refresh(self) -> None:
        self.providers = detect_providers(self.router_cfg)

    def route(self, task_type: str) -> RouteDecision:
        route = self._routes.get(task_type)
        if not route:
            # Unknown tasks default to local/rule — never silently escalate to expensive models.
            return RouteDecision(
                task_type=task_type,
                preferred_provider="local",
                selected_provider="local",
                selected_model=None,
                execution_mode="RULE_BASED",
                decision_source="FALLBACK",
                reason="unknown task_type; default RULE_BASED/local",
                expensive=False,
            )

        preferred = route["preferred_provider"]
        fallbacks = list(route.get("fallback_providers") or [])
        execution_mode = route.get("execution_mode", "MODEL")
        expensive = float(route.get("max_cost") or 0) >= 0.5

        if execution_mode == "RULE_BASED":
            return RouteDecision(
                task_type=task_type,
                preferred_provider=preferred,
                selected_provider="local",
                selected_model=None,
                fallback_providers=fallbacks,
                execution_mode="RULE_BASED",
                decision_source="CONFIG_DEFAULT",
                reason="low-value task uses RULE_BASED / local",
                expensive=False,
            )

        zero_spend = bool(self.budget_cfg.get("ZERO_EXTERNAL_SPEND", False))
        expensive_enabled = bool(self.budget_cfg.get("EXPENSIVE_MODEL_CALLS_ENABLED", False))
        cheap_enabled = bool(self.budget_cfg.get("CHEAP_MODEL_CALLS_ENABLED", False))

        # Hard block when zero-spend locked.
        if zero_spend:
            return RouteDecision(
                task_type=task_type,
                preferred_provider=preferred,
                selected_provider=None,
                selected_model=None,
                fallback_providers=fallbacks,
                execution_mode="MODEL",
                decision_source="CONFIG_DEFAULT",
                reason="ZERO_EXTERNAL_SPEND=true — route computed but call blocked",
                expensive=True,
            )

        # Expensive tasks require explicit enable; cheap tasks need CHEAP_MODEL_CALLS_ENABLED.
        if expensive and not expensive_enabled:
            return RouteDecision(
                task_type=task_type,
                preferred_provider=preferred,
                selected_provider=None,
                selected_model=None,
                fallback_providers=fallbacks,
                execution_mode="MODEL",
                decision_source="CONFIG_DEFAULT",
                reason="EXPENSIVE_MODEL_CALLS_ENABLED=false — route computed but call blocked",
                expensive=True,
            )
        if (not expensive) and (not cheap_enabled):
            return RouteDecision(
                task_type=task_type,
                preferred_provider=preferred,
                selected_provider=None,
                selected_model=None,
                fallback_providers=fallbacks,
                execution_mode="MODEL",
                decision_source="CONFIG_DEFAULT",
                reason="CHEAP_MODEL_CALLS_ENABLED=false — route computed but call blocked",
                expensive=False,
            )

        candidates = [preferred] + [p for p in fallbacks if p != preferred]
        selected = None
        for pid in candidates:
            health = self.providers.get(pid)
            if health and health.status == "AVAILABLE":
                selected = pid
                break

        model = None
        if selected:
            model_key = (
                self.router_cfg.get("providers", {})
                .get(selected, {})
                .get("default_model_config_key")
            )
            model = self.router_cfg.get("models", {}).get(model_key) if model_key else None

        reason = (
            f"selected={selected or 'NONE'} preferred={preferred}"
            if selected
            else f"no available provider among {candidates}"
        )
        return RouteDecision(
            task_type=task_type,
            preferred_provider=preferred,
            selected_provider=selected,
            selected_model=model,
            fallback_providers=fallbacks,
            execution_mode=execution_mode,
            decision_source="CONFIG_DEFAULT" if selected else "FALLBACK",
            reason=reason,
            expensive=expensive,
        )

    def record_model_call(
        self,
        *,
        provider: str | None,
        model: str | None,
        task_type: str,
        prompt_version: str,
        input_evidence_ids: list[str],
        input_payload: str,
        output_payload: str,
        latency_ms: float,
        estimated_cost: float,
        status: str,
    ) -> dict[str, Any]:
        """Append lineage row to memory/model_calls.jsonl. Never stores secrets."""
        MEMORY_DIR.mkdir(parents=True, exist_ok=True)
        row = {
            "model_call_id": str(uuid.uuid4()),
            "provider": provider,
            "model": model,
            "task_type": task_type,
            "prompt_version": prompt_version,
            "input_evidence_ids": input_evidence_ids,
            "input_hash": hashlib.sha256(input_payload.encode("utf-8")).hexdigest(),
            "output_hash": hashlib.sha256(output_payload.encode("utf-8")).hexdigest(),
            "latency": latency_ms,
            "estimated_cost": estimated_cost,
            "status": status,
            "timestamp": _utc_now(),
            "decision_source": "AGENT_DECISION",
        }
        path = MEMORY_DIR / "model_calls.jsonl"
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return row

    def health_summary(self) -> dict[str, Any]:
        return {
            "policy": "TASK -> BRAIN_ROUTER -> BEST_AVAILABLE_MODEL",
            "providers": {k: asdict(v) for k, v in self.providers.items()},
            "expensive_calls_enabled": bool(
                self.budget_cfg.get("EXPENSIVE_MODEL_CALLS_ENABLED", False)
            ),
        }
