"""Generation budget tracking for Autonomous Music Label V2."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.config_loader import load_config
from agents.music_label_agent.paths import CONFIG_PATH, ensure_dirs


@dataclass
class BudgetState:
    date: str
    candidates_generated: int = 0
    suno_jobs: int = 0
    render_jobs: int = 0
    retries: int = 0
    failures: int = 0
    generation_cost_units: float = 0.0
    generation_time_sec: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "date": self.date,
            "candidates_generated": self.candidates_generated,
            "suno_jobs": self.suno_jobs,
            "render_jobs": self.render_jobs,
            "retries": self.retries,
            "failures": self.failures,
            "generation_cost_units": self.generation_cost_units,
            "generation_time_sec": self.generation_time_sec,
        }


def _budget_path() -> Path:
    return ensure_dirs()["memory"] / "budget_state.json"


def load_budget_config() -> dict[str, Any]:
    cfg = load_config(CONFIG_PATH)
    return cfg.get("generation_budget") or {}


def load_budget_state() -> BudgetState:
    p = _budget_path()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if not p.is_file():
        return BudgetState(date=today)
    raw = json.loads(p.read_text(encoding="utf-8"))
    if raw.get("date") != today:
        return BudgetState(date=today)
    return BudgetState(
        date=today,
        candidates_generated=int(raw.get("candidates_generated") or 0),
        suno_jobs=int(raw.get("suno_jobs") or 0),
        render_jobs=int(raw.get("render_jobs") or 0),
        retries=int(raw.get("retries") or 0),
        failures=int(raw.get("failures") or 0),
        generation_cost_units=float(raw.get("generation_cost_units") or 0),
        generation_time_sec=float(raw.get("generation_time_sec") or 0),
    )


def save_budget_state(state: BudgetState) -> None:
    _budget_path().write_text(json.dumps(state.to_dict(), indent=2) + "\n", encoding="utf-8")


def can_spend(*, candidates: int = 0, suno: int = 0, renders: int = 0, retries: int = 0) -> tuple[bool, str]:
    limits = load_budget_config()
    state = load_budget_state()
    if state.candidates_generated + candidates > int(limits.get("max_candidates_per_day") or 24):
        return False, "max_candidates_per_day"
    if state.suno_jobs + suno > int(limits.get("max_suno_jobs") or 12):
        return False, "max_suno_jobs"
    if state.render_jobs + renders > int(limits.get("max_render_jobs") or 3):
        return False, "max_render_jobs"
    if state.retries + retries > int(limits.get("max_retries") or 2):
        return False, "max_retries"
    return True, ""


def record_spend(
    *,
    candidates: int = 0,
    suno: int = 0,
    renders: int = 0,
    retries: int = 0,
    failures: int = 0,
    cost_units: float = 0.0,
    time_sec: float = 0.0,
) -> BudgetState:
    state = load_budget_state()
    state.candidates_generated += candidates
    state.suno_jobs += suno
    state.render_jobs += renders
    state.retries += retries
    state.failures += failures
    state.generation_cost_units += cost_units
    state.generation_time_sec += time_sec
    save_budget_state(state)
    return state
