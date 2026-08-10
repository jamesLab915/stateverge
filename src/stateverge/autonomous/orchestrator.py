"""Autonomous orchestrator — discover next work, run workers, persist status."""

from __future__ import annotations

import json
import os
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
from stateverge.autonomous.youtube_auth import auth_health
from stateverge.autonomous import workers


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def compute_autonomous_level(status: dict[str, Any]) -> int:
    """Evidence-based level 0–5 (never claim 5 from closed-loop alone)."""
    flags = status.get("flags") or {}
    counts = status.get("asset_counts") or {}
    mode = str(status.get("mode") or "SAFE").upper()
    level = 0
    if status.get("analysis"):
        level = 0
    if (
        counts.get("EDIT_PLANNED", 0)
        + counts.get("METADATA_READY", 0)
        + counts.get("QC_PASSED", 0)
        + counts.get("RENDERED", 0)
        > 0
    ):
        level = 1
    # Level 2: verified private upload lineage exists
    if flags.get("CLOSED_LOOP_VERIFIED") or any(
        counts.get(k, 0) > 0 for k in ("UPLOADED", "PUBLISHED", "LEARNING_COMPLETE", "ANALYTICS_PENDING")
    ):
        # confirm youtube id somewhere
        level = 2
    if flags.get("YOUTUBE_FEEDBACK_LOOP_V1_READY") and flags.get("LEARNING_ENGINE_V1_READY"):
        level = 3
    if level >= 3 and os.environ.get("SV_AUTONOMOUS_PUBLISH") == "1":
        level = 4
    # Level 5 only with FULL_AUTO mode + publish+upload+render env + closed loop
    if (
        level >= 4
        and mode == "FULL_AUTO"
        and os.environ.get("SV_AUTONOMOUS_UPLOAD") == "1"
        and os.environ.get("SV_AUTONOMOUS_RENDER") == "1"
        and os.environ.get("SV_AUTONOMOUS_PUBLISH") == "1"
        and flags.get("STATEVERGE_AUTONOMOUS_V1_READY")
        and flags.get("CLOSED_LOOP_VERIFIED")
    ):
        level = 5
    return level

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
        yt_auth = auth_health()
        evidence_path = self.root / "data" / "autonomous" / "CLOSED_LOOP_EVIDENCE.json"
        evidence = None
        if evidence_path.is_file():
            try:
                evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                evidence = None
        learn = self.db.latest_learning_run()
        status: dict[str, Any] = {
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
            "analytics": True,
            "learning": True,
            "experiments": True,
            "policy_intelligence": (self.root / "docs" / "autonomous" / "youtube_policy").is_dir(),
            "scheduler": True,
            "dashboard": True,
            "closed_loop_verified": bool(evidence and evidence.get("CLOSED_LOOP_VERIFIED")),
            "asset_counts": counts,
            "strategy_version": strategy.get("strategy_version"),
            "strategy_confidence": strategy.get("confidence"),
            "strategy_data_source": strategy.get("data_source") or "INTERNAL_HEURISTIC",
            "youtube_auth": yt_auth,
            "analytics_rows": self.db.analytics_count(),
            "latest_learning_run_id": (learn or {}).get("learning_run_id"),
            "health": collect_health(self.cfg, root=self.root),
            "flags": {
                "DAVINCI_FOLDER_STUDIO_V1_READY": studio_ready,
                "AUTONOMOUS_ORCHESTRATOR_V1_READY": True,
                "YOUTUBE_FEEDBACK_LOOP_V1_READY": False,
                "LEARNING_ENGINE_V1_READY": False,
                "STATEVERGE_AUTONOMOUS_V1_READY": False,
                "CLOSED_LOOP_VERIFIED": bool(evidence and evidence.get("CLOSED_LOOP_VERIFIED")),
            },
            **(extra or {}),
        }
        # Evidence gates
        has_upload = any(counts.get(k, 0) > 0 for k in ("UPLOADED", "PUBLISHED", "ANALYTICS_PENDING", "LEARNING_COMPLETE"))
        has_yt_id = False
        with self.db.connect() as conn:
            hit = conn.execute(
                "SELECT youtube_video_id FROM assets WHERE youtube_video_id IS NOT NULL AND youtube_video_id!='' LIMIT 1"
            ).fetchone()
            has_yt_id = bool(hit)
        real_learn = bool(learn and str(learn.get("data_source") or "") == "REAL_YOUTUBE_DATA" and learn.get("ok"))
        status["flags"]["LEARNING_ENGINE_V1_READY"] = real_learn and self.db.analytics_count() >= 8
        status["flags"]["YOUTUBE_FEEDBACK_LOOP_V1_READY"] = bool(
            has_yt_id
            and self.db.analytics_count() >= 1
            and real_learn
            and status["flags"]["CLOSED_LOOP_VERIFIED"]
        )
        status["flags"]["STATEVERGE_AUTONOMOUS_V1_READY"] = bool(
            status["flags"]["YOUTUBE_FEEDBACK_LOOP_V1_READY"]
            and status["flags"]["CLOSED_LOOP_VERIFIED"]
            and evidence
            and evidence.get("next_asset_decision_strategy")
            and evidence.get("new_strategy")
            and evidence.get("next_asset_decision_strategy") == evidence.get("new_strategy")
        )
        status["AUTONOMOUS_LEVEL"] = compute_autonomous_level(status)
        # system stays ONLINE even if publisher degraded
        sys_health = status["health"].get("system") or "ONLINE"
        if yt_auth.get("publisher") == "NEEDS_ACCOUNT_REAUTH":
            status["publisher_status"] = "NEEDS_ACCOUNT_REAUTH"
            attn = list(status.get("attention") or [])
            if "NEEDS_ACCOUNT_REAUTH" not in attn:
                attn.append("NEEDS_ACCOUNT_REAUTH")
            status["attention"] = attn
        else:
            status["publisher_status"] = yt_auth.get("publisher") or "UNKNOWN"
        status["system"] = sys_health

        dash = build_dashboard(status=status, cfg=self.cfg, root=self.root, memory=self.memory)
        paths = write_dashboard_artifacts(dash, root=self.root)
        status["dashboard_paths"] = paths
        status["attention"] = list(dict.fromkeys((status.get("attention") or []) + (dash.get("attention") or [])))
        status["queue_next"] = dash.get("queue_next")
        self.status_path.parent.mkdir(parents=True, exist_ok=True)
        self.status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return status

    def _limits(self) -> dict[str, int]:
        lim = self.cfg.get("limits") or {}
        return {
            "discover": int(lim.get("max_discover_per_cycle") or self.cfg.get("max_discover_per_cycle") or 10),
            "analyze": int(lim.get("max_analyze_per_cycle") or 5),
            "decide": int(lim.get("max_decide_per_cycle") or 5),
            "plan": int(lim.get("max_plan_per_cycle") or 3),
            "render": int(lim.get("max_render_per_cycle") or 1),
            "qc": int(lim.get("max_qc_per_cycle") or 3),
            "metadata": int(lim.get("max_metadata_per_cycle") or 3),
            "upload": 1,
        }

    def cycle(self) -> dict[str, Any]:
        run_id = uuid.uuid4().hex[:12]
        started = _utc()
        results: dict[str, Any] = {"run_id": run_id, "started_at": started, "steps": {}}
        L = self._limits()

        results["steps"]["recover"] = workers.worker_recover_stuck(self.db, limit=200)
        # temporarily override discover limit via cfg copy
        cfg = dict(self.cfg)
        cfg["max_discover_per_cycle"] = L["discover"]
        results["steps"]["discover"] = workers.worker_discover(self.db, cfg)
        # geo_understand is best-effort; never blocks analyze
        try:
            results["steps"]["geo_understand"] = workers.worker_geo_understand(self.db, cfg, limit=min(3, L["analyze"]))
        except Exception as exc:
            results["steps"]["geo_understand"] = {"degraded": True, "error": repr(exc)}
        results["steps"]["analyze"] = workers.worker_ingest_analyze(self.db, cfg, limit=L["analyze"])
        results["steps"]["decide"] = workers.worker_score_decide(self.db, cfg, self.memory, limit=L["decide"])
        results["steps"]["plan"] = workers.worker_plan(self.db, cfg, self.memory, limit=L["plan"])
        results["steps"]["render"] = workers.worker_render(self.db, cfg, limit=L["render"])
        results["steps"]["qc"] = workers.worker_qc(self.db, cfg, limit=L["qc"])
        results["steps"]["metadata"] = workers.worker_metadata(self.db, cfg, self.memory, limit=L["metadata"])
        results["steps"]["upload"] = workers.worker_upload(self.db, cfg, limit=1)
        results["steps"]["analytics"] = workers.worker_analytics(self.db, cfg)
        results["steps"]["learn"] = workers.worker_learn(self.db, cfg, self.memory)

        results["finished_at"] = _utc()
        results["ok"] = True
        status = self.write_status({"last_run": results})
        results["system_status"] = {
            "flags": status.get("flags"),
            "asset_counts": status.get("asset_counts"),
            "strategy_version": status.get("strategy_version"),
            "AUTONOMOUS_LEVEL": status.get("AUTONOMOUS_LEVEL"),
            "publisher_status": status.get("publisher_status"),
        }
        prog = self.root / "docs" / "autonomous" / "progress" / f"{datetime.now().strftime('%Y%m%d')}.jsonl"
        prog.parent.mkdir(parents=True, exist_ok=True)
        with prog.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": _utc(), "run_id": run_id, "steps": results["steps"]}, ensure_ascii=False) + "\n")
        return results

    def run_forever(self, *, sleep_sec: float = 120.0) -> None:
        while True:
            try:
                out = self.cycle()
                print(
                    json.dumps(
                        {
                            "heartbeat": _utc(),
                            "run_id": out.get("run_id"),
                            "counts": out.get("system_status", {}).get("asset_counts"),
                            "level": out.get("system_status", {}).get("AUTONOMOUS_LEVEL"),
                            "publisher": out.get("system_status", {}).get("publisher_status"),
                        },
                        ensure_ascii=False,
                    ),
                    flush=True,
                )
            except Exception as exc:
                self.db.event("orchestrator_error", repr(exc))
                print(json.dumps({"error": repr(exc), "ts": _utc()}), flush=True)
            time.sleep(sleep_sec)
