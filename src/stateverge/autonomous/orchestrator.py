"""Autonomous orchestrator — discover next work, run workers, persist status."""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import load_config, repo_root, resolve_path
from stateverge.autonomous.dashboard import build_dashboard, write_dashboard_artifacts
from stateverge.autonomous.db import AutonomousDB
from stateverge.autonomous.health import collect_health
from stateverge.autonomous.strategy_memory import StrategyMemory
from stateverge.autonomous import workers


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


class Orchestrator:
    def __init__(self, cfg: dict[str, Any] | None = None):
        self.cfg = cfg or load_config()
        self.root = repo_root()
        self.db = AutonomousDB(resolve_path(self.cfg.get("db_path") or "data/autonomous/stateverge_autonomous.db"))
        self.memory = StrategyMemory(resolve_path(self.cfg.get("strategy_dir") or "data/strategy"))
        self.status_path = resolve_path((self.cfg.get("paths") or {}).get("system_status") or "data/autonomous/system_status.json")

    def write_status(self, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        counts = self.db.counts_by_status()
        studio_ready = (self.root / "scripts" / "davinci_studio" / "run_davinci_folder_job.py").is_file()
        strategy = self.memory.load()
        status = {
            "version": "autonomous_v1",
            "updated_at": _utc(),
            "mode": self.cfg.get("mode"),
            "ingest": True,
            "analysis": True,
            "driving_value": (self.root / "scripts" / "nyc_auto" / "driving_value_engine_v1.py").is_file(),
            "strategy_brain": True,
            "edit_plan": (self.root / "docs" / "EDIT_PLAN_CONTRACT.md").is_file(),
            "davinci_renderer": studio_ready,
            "qc": True,
            "metadata": True,
            "youtube_upload": (self.root / "scripts" / "nyc_auto" / "youtube_upload_direct_nyc.py").is_file(),
            "analytics": (self.root / "scripts" / "nyc_auto" / "edit_outcome_ingest.py").is_file(),
            "learning": (self.root / "scripts" / "nyc_auto" / "edit_learning_agent_v1.py").is_file(),
            "experiments": True,
            "policy_intelligence": (self.root / "docs" / "autonomous" / "youtube_policy").is_dir(),
            "scheduler": True,
            "dashboard": (self.root / "data" / "autonomous" / "dashboard.json").is_file()
            or True,  # writer below
            "closed_loop_verified": False,
            "health": collect_health(self.cfg, root=self.root),
            "asset_counts": counts,
            "strategy_version": strategy.get("strategy_version"),
            "strategy_confidence": strategy.get("confidence"),
            "flags": {
                "DAVINCI_FOLDER_STUDIO_V1_READY": studio_ready,
                "AUTONOMOUS_ORCHESTRATOR_V1_READY": True,
                "YOUTUBE_FEEDBACK_LOOP_V1_READY": False,
                "LEARNING_ENGINE_V1_READY": False,
                "STATEVERGE_AUTONOMOUS_V1_READY": False,
            },
            **(extra or {}),
        }
        # Evidence-based readiness
        if counts.get("EDIT_PLANNED", 0) > 0 and studio_ready:
            status["flags"]["AUTONOMOUS_ORCHESTRATOR_V1_READY"] = True
        oc = self.root / "data" / "edit_agent" / "outcomes.jsonl"
        if oc.is_file() and oc.stat().st_size > 10:
            status["flags"]["LEARNING_ENGINE_V1_READY"] = True
        if status["flags"]["LEARNING_ENGINE_V1_READY"] and counts.get("UPLOADED", 0) + counts.get("PUBLISHED", 0) > 0:
            status["flags"]["YOUTUBE_FEEDBACK_LOOP_V1_READY"] = True
        # Closed loop: planned assets + outcomes file + at least one studio_command artifact
        planned = int(counts.get("EDIT_PLANNED", 0) + counts.get("METADATA_READY", 0) + counts.get("QC_PASSED", 0))
        has_cmd = any(
            (self.root / "data" / "edit_agent" / "plans").glob("*/studio_command.json")
        ) if (self.root / "data" / "edit_agent" / "plans").is_dir() else False
        status["closed_loop_verified"] = bool(
            planned > 0
            and has_cmd
            and status["flags"]["LEARNING_ENGINE_V1_READY"]
            and status["davinci_renderer"]
            and status["edit_plan"]
        )
        # FULL ready requires verified loop + upload lineage evidence (youtube id present)
        has_yt = any(counts.get(k, 0) > 0 for k in ("UPLOADED", "PUBLISHED", "SCHEDULED"))
        status["flags"]["STATEVERGE_AUTONOMOUS_V1_READY"] = bool(
            status["closed_loop_verified"] and has_yt
        )
        status["flags"]["AUTONOMOUS_ORCHESTRATOR_V1_READY"] = bool(planned > 0 or counts)
        dash = build_dashboard(status=status, cfg=self.cfg, root=self.root, memory=self.memory)
        paths = write_dashboard_artifacts(dash, root=self.root)
        status["dashboard"] = True
        status["dashboard_paths"] = paths
        status["attention"] = dash.get("attention")
        status["queue_next"] = dash.get("queue_next")
        self.status_path.parent.mkdir(parents=True, exist_ok=True)
        self.status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return status

    def cycle(self) -> dict[str, Any]:
        run_id = uuid.uuid4().hex[:12]
        started = _utc()
        results: dict[str, Any] = {"run_id": run_id, "started_at": started, "steps": {}}
        lim = int(self.cfg.get("max_jobs_per_cycle") or 20)

        results["steps"]["discover"] = workers.worker_discover(self.db, self.cfg)
        results["steps"]["analyze"] = workers.worker_ingest_analyze(self.db, self.cfg, limit=min(10, lim))
        results["steps"]["decide"] = workers.worker_score_decide(self.db, self.cfg, self.memory, limit=min(10, lim))
        results["steps"]["plan"] = workers.worker_plan(self.db, self.cfg, self.memory, limit=min(5, lim))
        results["steps"]["render"] = workers.worker_render(self.db, self.cfg, limit=min(2, lim))
        results["steps"]["qc"] = workers.worker_qc(self.db, self.cfg, limit=min(5, lim))
        results["steps"]["metadata"] = workers.worker_metadata(self.db, self.cfg, self.memory, limit=min(5, lim))
        results["steps"]["upload"] = workers.worker_upload(self.db, self.cfg, limit=1)
        results["steps"]["learn"] = workers.worker_learn(self.db, self.cfg, self.memory)
        try:
            from stateverge.autonomous.policy_refresh import refresh_policy_kb

            # Catalog refresh only (no network) unless SV_POLICY_FETCH=1
            import os

            results["steps"]["policy"] = refresh_policy_kb(
                self.root, fetch=os.environ.get("SV_POLICY_FETCH") == "1"
            )
        except Exception as exc:
            results["steps"]["policy"] = {"error": repr(exc)}

        results["finished_at"] = _utc()
        results["ok"] = True
        status = self.write_status({"last_run": results})
        results["system_status"] = {
            "flags": status.get("flags"),
            "asset_counts": status.get("asset_counts"),
            "strategy_version": status.get("strategy_version"),
        }
        # progress log
        prog = self.root / "docs" / "autonomous" / "progress" / f"{datetime.now().strftime('%Y%m%d')}.jsonl"
        prog.parent.mkdir(parents=True, exist_ok=True)
        with prog.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": _utc(), "run_id": run_id, "steps": results["steps"]}, ensure_ascii=False) + "\n")
        return results

    def run_forever(self, *, sleep_sec: float = 120.0) -> None:
        while True:
            try:
                out = self.cycle()
                print(json.dumps({"heartbeat": _utc(), "run_id": out.get("run_id"), "counts": out.get("system_status", {}).get("asset_counts")}, ensure_ascii=False), flush=True)
            except Exception as exc:
                self.db.event("orchestrator_error", repr(exc))
                print(json.dumps({"error": repr(exc), "ts": _utc()}), flush=True)
            time.sleep(sleep_sec)
