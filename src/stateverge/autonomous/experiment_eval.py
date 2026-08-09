"""Evaluate assigned experiments after metrics exist (single-variable)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from stateverge.autonomous.db import AutonomousDB
from stateverge.autonomous.strategy_memory import StrategyMemory


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def evaluate_experiments(db: AutonomousDB, memory: StrategyMemory) -> dict[str, Any]:
    """Mark experiments WIN/LOSE/INCONCLUSIVE from REAL_YOUTUBE_DATA views."""
    if not memory.experiments_path.is_file():
        return {"evaluated": 0}
    lines = memory.experiments_path.read_text(encoding="utf-8").splitlines()
    rows = []
    for line in lines:
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    # group by experiment name + arm using linked assets
    evaluated = 0
    results = []
    with db.connect() as conn:
        assets = conn.execute(
            "SELECT asset_id, experiment_id, youtube_video_id, meta_json FROM assets WHERE experiment_id IS NOT NULL"
        ).fetchall()
    by_exp: dict[str, list[dict[str, Any]]] = {}
    for a in assets:
        eid = str(a["experiment_id"])
        vid = a["youtube_video_id"]
        if not vid:
            continue
        views = None
        with db.connect() as conn:
            snap = conn.execute(
                "SELECT views FROM analytics_snapshots WHERE youtube_video_id=? ORDER BY id DESC LIMIT 1",
                (vid,),
            ).fetchone()
            if snap:
                views = snap["views"]
        meta = {}
        try:
            meta = json.loads(a["meta_json"] or "{}")
        except Exception:
            pass
        exp = (meta.get("experiment") or {})
        by_exp.setdefault(eid, []).append(
            {
                "arm": exp.get("arm"),
                "views": views,
                "youtube_video_id": vid,
                "name": exp.get("name"),
            }
        )
    for eid, items in by_exp.items():
        treat = [i for i in items if i.get("arm") == "treatment" and i.get("views") is not None]
        ctrl = [i for i in items if i.get("arm") == "control" and i.get("views") is not None]
        if len(treat) + len(ctrl) < 1:
            verdict = "INCONCLUSIVE"
        elif not treat or not ctrl:
            verdict = "INCONCLUSIVE"
        else:
            mt = sum(int(i["views"]) for i in treat) / len(treat)
            mc = sum(int(i["views"]) for i in ctrl) / len(ctrl)
            if mt > mc * 1.15:
                verdict = "WIN"
            elif mc > mt * 1.15:
                verdict = "LOSE"
            else:
                verdict = "INCONCLUSIVE"
        row = {
            "ts": _utc(),
            "experiment_id": eid,
            "status": "evaluated",
            "verdict": verdict,
            "n_treatment": len(treat),
            "n_control": len(ctrl),
            "data_source": "REAL_YOUTUBE_DATA",
        }
        with memory.experiments_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        memory.append_observation(
            f"Experiment {eid} → {verdict}",
            evidence=row,
            level=2,
        )
        results.append(row)
        evaluated += 1
    return {"evaluated": evaluated, "results": results}
