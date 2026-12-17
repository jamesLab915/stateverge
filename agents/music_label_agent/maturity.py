"""Strategy maturity: COLD_START / LEARNING / MATURE."""

from __future__ import annotations

from typing import Any

from agents.config_loader import load_config
from agents.music_label_agent.memory import read_jsonl
from agents.music_label_agent.paths import CONFIG_PATH


def valid_experiment_count() -> int:
    exps = read_jsonl("experiments.jsonl", limit=500)
    return sum(1 for e in exps if e.get("qc_ok") or e.get("status") == "complete")


def strategy_maturity_state() -> str:
    cfg = load_config(CONFIG_PATH)
    th = cfg.get("maturity_thresholds") or {}
    n = valid_experiment_count()
    if n < int(th.get("cold_start_max") or 5):
        return "COLD_START"
    if n < int(th.get("learning_max") or 20):
        return "LEARNING"
    return "MATURE"


def experiment_mix_for_maturity(state: str | None = None) -> dict[str, float]:
    cfg = load_config(CONFIG_PATH)
    state = state or strategy_maturity_state()
    mixes = cfg.get("experiment_mix_by_maturity") or {}
    default = mixes.get(state) or cfg.get("experiment_mix") or {}
    return {
        "exploit": float(default.get("exploit", 0.5)),
        "explore": float(default.get("explore", 0.3)),
        "wildcard": float(default.get("wildcard", 0.2)),
    }


def signal_weights_for_maturity(state: str | None = None) -> dict[str, float]:
    cfg = load_config(CONFIG_PATH)
    state = state or strategy_maturity_state()
    weights = cfg.get("signal_weights") or {}
    base = dict(weights.get("cold_start") or {})
    mature = dict(weights.get("mature") or {})
    learning = dict(weights.get("learning") or base)

    if state == "COLD_START":
        return base
    if state == "LEARNING":
        # Gradual shift toward own audience
        out = {}
        for k in set(base) | set(mature):
            out[k] = round(0.5 * float(base.get(k, 0)) + 0.5 * float(mature.get(k, 0)), 3)
        return out
    return mature


def maturity_snapshot() -> dict[str, Any]:
    state = strategy_maturity_state()
    return {
        "state": state,
        "valid_experiments": valid_experiment_count(),
        "experiment_mix": experiment_mix_for_maturity(state),
        "signal_weights": signal_weights_for_maturity(state),
    }
