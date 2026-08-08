"""Unified strategy memory — single current strategy + append-only history."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_STRATEGY: dict[str, Any] = {
    "strategy_version": "nyc_driving_heuristic_v1",
    "updated_at": None,
    "confidence": 0.35,
    "cold_start": True,
    "exploration_rate": 0.15,
    "prefer_production": "long",
    "min_value_score_long": 70.0,
    "min_duration_sec_long": 900,
    "default_renderer": "davinci_folder_studio",
    "default_mode_long": "driving_music",
    "default_mode_ferry": "ferry_real",
    "default_mode_shorts": "shorts_cinematic",
    "audio_policy": "original_or_driving_music",
    "opening_strategy": "strong_scene_first",
    "title_family": "LOCATION_FIRST",
    "thumbnail_strategy": "landmark_or_skyline",
    "skip_if_duplicate_route": True,
    "notes": "Cold-start defaults; overwritten by learning when sample size allows.",
    "lessons": [],
}


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


class StrategyMemory:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.current_path = self.root / "current_strategy.json"
        self.history_path = self.root / "strategy_history.jsonl"
        self.observations_path = self.root / "learning_observations.jsonl"
        self.hypotheses_path = self.root / "hypotheses.jsonl"
        self.experiments_path = self.root / "experiments.jsonl"
        self.lessons_path = self.root / "lessons.jsonl"
        if not self.current_path.is_file():
            self.write_current(DEFAULT_STRATEGY, reason="bootstrap", supporting={"source": "default"})

    def load(self) -> dict[str, Any]:
        return json.loads(self.current_path.read_text(encoding="utf-8"))

    def write_current(
        self,
        strategy: dict[str, Any],
        *,
        reason: str,
        supporting: dict[str, Any] | None = None,
        old: dict[str, Any] | None = None,
    ) -> str:
        prev = old if old is not None else (self.load() if self.current_path.is_file() else {})
        strategy = dict(strategy)
        strategy["updated_at"] = _utc()
        ver = str(strategy.get("strategy_version") or "nyc_driving_v1")
        # backup
        bak = self.root / "backups"
        bak.mkdir(exist_ok=True)
        if self.current_path.is_file():
            shutil.copy2(self.current_path, bak / f"strategy_{ver}_{datetime.now().strftime('%Y%m%dT%H%M%SZ')}.json")
        self.current_path.write_text(json.dumps(strategy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        hist = {
            "ts": _utc(),
            "old_version": prev.get("strategy_version"),
            "new_version": ver,
            "reason": reason,
            "supporting": supporting or {},
            "diff_keys": sorted(set(strategy) | set(prev)),
        }
        with self.history_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(hist, ensure_ascii=False) + "\n")
        return ver

    def append_observation(self, text: str, *, evidence: dict[str, Any] | None = None, level: int = 1) -> None:
        row = {"ts": _utc(), "level": level, "text": text, "evidence": evidence or {}}
        with self.observations_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    def append_hypothesis(self, text: str, *, status: str = "open") -> None:
        row = {"ts": _utc(), "text": text, "status": status}
        with self.hypotheses_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    def bump_from_learning(self, *, n_outcomes: int, label_counts: dict[str, int]) -> str | None:
        """Conservative strategy bump when enough outcomes exist (idempotent per fingerprint)."""
        cur = self.load()
        min_n = 8
        fingerprint = f"n={n_outcomes}|g={label_counts.get('good', 0)}|b={label_counts.get('bad', 0)}|m={label_counts.get('meh', 0)}"
        if n_outcomes < min_n:
            # Avoid spamming observations every cycle
            if cur.get("last_learn_fingerprint") != fingerprint:
                self.append_observation(
                    f"Cold start: only {n_outcomes} outcomes; no strategy bump",
                    evidence={"n": n_outcomes, "labels": label_counts},
                    level=1,
                )
                cur2 = dict(cur)
                cur2["last_learn_fingerprint"] = fingerprint
                self.current_path.write_text(json.dumps(cur2, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            return None
        if cur.get("last_learn_fingerprint") == fingerprint and not cur.get("cold_start"):
            return None  # already applied this evidence set
        good = int(label_counts.get("good") or 0)
        bad = int(label_counts.get("bad") or 0)
        new = dict(cur)
        new["cold_start"] = False
        new["confidence"] = min(0.9, 0.35 + 0.05 * (n_outcomes / 10))
        new["last_learn_fingerprint"] = fingerprint
        # Slightly raise bar if many bads; lower if many goods
        base = float(cur.get("min_value_score_long") or 70)
        if bad > good:
            new["min_value_score_long"] = min(85.0, base + 2.0)
            reason = "raise_min_value_score_after_bad_outcomes"
        elif good > bad:
            new["min_value_score_long"] = max(65.0, base - 1.0)
            reason = "relax_min_value_score_after_good_outcomes"
        else:
            reason = "refresh_confidence_only"
        base_ver = str(cur.get("strategy_version") or "nyc_driving_heuristic_v1")
        if "_v" in base_ver:
            stem, _, num = base_ver.rpartition("_v")
            try:
                new["strategy_version"] = f"{stem}_v{int(num) + 1}"
            except ValueError:
                new["strategy_version"] = f"{base_ver}_learned"
        else:
            new["strategy_version"] = f"{base_ver}_v2"
        self.write_current(new, reason=reason, supporting={"n_outcomes": n_outcomes, "labels": label_counts}, old=cur)
        self.append_observation(reason, evidence={"labels": label_counts}, level=3)
        return str(new["strategy_version"])
