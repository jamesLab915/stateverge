"""Suno monthly credit ledger — track planned vs spent against 10k/month."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.config_loader import CODE_ROOT, load_config

BUDGET_PATH = CODE_ROOT / "config" / "suno_monthly_budget.yaml"


def load_budget() -> dict[str, Any]:
    return load_config(BUDGET_PATH)


def _ledger_path() -> Path:
    from agents.trend_drive.paths import trend_drive_paths

    p = trend_drive_paths()["research"] / "suno_credit_ledger.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def _month_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def read_ledger(*, month: str | None = None) -> list[dict[str, Any]]:
    p = _ledger_path()
    if not p.is_file():
        return []
    month = month or _month_key()
    rows: list[dict[str, Any]] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if str(row.get("month") or "") == month:
            rows.append(row)
    return rows


def spent_credits(*, month: str | None = None) -> int:
    return sum(
        int(r.get("credits") or 0)
        for r in read_ledger(month=month)
        if r.get("action") in ("suno_execute", "suno_submit")
    )


def planned_credits(*, month: str | None = None) -> int:
    return sum(
        int(r.get("credits") or 0)
        for r in read_ledger(month=month)
        if r.get("action") == "plan_catalog"
    )


def append_ledger(row: dict[str, Any]) -> None:
    p = _ledger_path()
    row.setdefault("month", _month_key())
    row.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def plan_channel_submits(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Compute submit counts from budget caps and monthly pool."""
    cfg = cfg or load_budget()
    monthly = int(cfg.get("monthly_credits") or 10000)
    reserve = int(cfg.get("reserve_credits") or 1000)
    per_submit = int(cfg.get("credits_per_submit") or 10)
    usable = monthly - reserve
    channels = cfg.get("channels") or {}

    plan: dict[str, Any] = {
        "month": _month_key(),
        "monthly_credits": monthly,
        "reserve_credits": reserve,
        "usable_credits": usable,
        "credits_per_submit": per_submit,
        "already_spent": spent_credits(),
        "already_planned": planned_credits(),
        "channels": {},
    }

    total_planned_credits = 0
    for ch_id, ch in channels.items():
        max_sub = int(ch.get("max_submits") or 0)
        pct = float(ch.get("credit_pct") or 0)
        by_pct = int(usable * pct / per_submit)
        submits = min(max_sub, by_pct) if max_sub else 0
        credits = submits * per_submit
        total_planned_credits += credits
        plan["channels"][ch_id] = {
            "submits": submits,
            "credits": credits,
            "tracks_per_brief": int(ch.get("tracks_per_brief") or 0),
            "label": ch.get("label") or ch_id,
        }

    plan["total_planned_credits"] = total_planned_credits
    plan["remaining_after_plan"] = usable - total_planned_credits - spent_credits()
    return plan


def budget_snapshot() -> dict[str, Any]:
    plan = plan_channel_submits()
    plan["spent"] = spent_credits()
    plan["planned_in_ledger"] = planned_credits()
    plan["remaining"] = int(plan["monthly_credits"]) - plan["spent"]
    return plan
