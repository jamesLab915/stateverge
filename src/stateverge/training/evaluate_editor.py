"""Evaluate candidate editor model offline; Agent may promote when gates pass."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def evaluate_editor(
    *,
    production_version: str,
    candidate_version: str,
    metrics: dict[str, Any] | None = None,
    allow_auto_promote: bool = False,
    min_accuracy_delta: float = 0.005,
    min_holdout_accuracy: float = 0.55,
) -> dict[str, Any]:
    metrics = metrics or {}
    cand_acc = float(
        metrics.get("candidate_holdout_accuracy")
        or metrics.get("holdout_binary_keep_acc")
        or metrics.get("holdout_accuracy")
        or 0.0
    )
    prod_acc = float(
        metrics.get("production_holdout_accuracy")
        or metrics.get("production_binary_keep_acc")
        or 0.0
    )
    delta = cand_acc - prod_acc
    beats = bool(metrics.get("candidate_beats_production"))
    if "candidate_beats_production" not in metrics:
        beats = delta >= float(min_accuracy_delta) and cand_acc >= float(min_holdout_accuracy)

    promotion_allowed = bool(allow_auto_promote) and beats and cand_acc >= float(min_holdout_accuracy)
    return {
        "ok": True,
        "production": production_version,
        "candidate": candidate_version,
        "candidate_holdout_accuracy": cand_acc,
        "production_holdout_accuracy": prod_acc,
        "accuracy_delta": round(delta, 4),
        "candidate_beats_production": beats,
        "promotion_allowed": promotion_allowed,
        "min_holdout_accuracy": min_holdout_accuracy,
        "min_accuracy_delta": min_accuracy_delta,
        "note": "Auto-promote only when allow_auto_promote and gates pass; else manual",
        "at": _utc(),
    }


def promote_candidate(
    *,
    candidate_path: Path,
    production_model_path: Path,
    production_pointer_path: Path,
    backup_dir: Path,
) -> dict[str, Any]:
    candidate_path = Path(candidate_path)
    production_model_path = Path(production_model_path)
    production_pointer_path = Path(production_pointer_path)
    backup_dir = Path(backup_dir)
    if not candidate_path.is_file():
        return {"ok": False, "error_code": "CANDIDATE_MISSING", "path": str(candidate_path)}

    cand = _load(candidate_path)
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backed = None
    if production_model_path.is_file():
        backed = backup_dir / f"editor_ranker_production_{stamp}.json"
        shutil.copy2(production_model_path, backed)

    production_model_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(candidate_path, production_model_path)
    pointer = {
        "version": cand.get("ranker_version") or f"promoted_{stamp}",
        "model_path": str(production_model_path),
        "candidate_path": str(candidate_path),
        "metrics": cand.get("metrics") or {},
        "promoted_at": _utc(),
        "backup_path": str(backed) if backed else None,
        "status": "production",
    }
    production_pointer_path.parent.mkdir(parents=True, exist_ok=True)
    production_pointer_path.write_text(json.dumps(pointer, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return {"ok": True, "pointer": pointer, "backup_path": str(backed) if backed else None}


def load_production(pointer_path: Path) -> dict[str, Any]:
    pointer = _load(Path(pointer_path))
    model_path = Path(str(pointer.get("model_path") or ""))
    model = _load(model_path) if model_path.is_file() else {}
    return {"pointer": pointer, "model": model}
