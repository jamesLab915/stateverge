"""Full lineage: asset ↔ edit_plan ↔ youtube ↔ learning."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from stateverge.autonomous.db import AutonomousDB


def lineage_for_asset(db: AutonomousDB, asset_id: str, *, root: Path) -> dict[str, Any]:
    row = db.get(asset_id)
    if not row:
        return {"ok": False, "error": "not_found", "asset_id": asset_id}
    meta: dict[str, Any] = {}
    try:
        meta = json.loads(row.get("meta_json") or "{}")
    except json.JSONDecodeError:
        pass
    yt = row.get("youtube_video_id")
    analytics: list[dict[str, Any]] = []
    if yt:
        with db.connect() as conn:
            arows = conn.execute(
                "SELECT * FROM analytics_snapshots WHERE youtube_video_id=? ORDER BY id DESC LIMIT 20",
                (yt,),
            ).fetchall()
            analytics = [dict(r) for r in arows]

    plan_path = row.get("edit_plan_path")
    plan = None
    if plan_path and Path(str(plan_path)).is_file():
        try:
            plan = json.loads(Path(str(plan_path)).read_text(encoding="utf-8"))
        except Exception:
            plan = {"path": plan_path, "error": "unreadable"}

    return {
        "ok": True,
        "asset_id": asset_id,
        "source_path": row.get("path"),
        "status": row.get("status"),
        "content_class": row.get("content_class"),
        "production_type": row.get("production_type"),
        "value_score": row.get("value_score"),
        "strategy_version": row.get("strategy_version"),
        "experiment_id": row.get("experiment_id"),
        "edit_plan_path": plan_path,
        "edit_plan": plan,
        "render_path": row.get("render_path"),
        "youtube_video_id": yt,
        "youtube_metadata": meta.get("youtube_metadata"),
        "understanding": meta.get("understanding"),
        "decision": meta.get("decision"),
        "analytics_snapshots": analytics,
        "version": row.get("version"),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
        "error": row.get("error"),
    }


def lineage_for_youtube(db: AutonomousDB, youtube_video_id: str, *, root: Path) -> dict[str, Any]:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT * FROM assets WHERE youtube_video_id=? LIMIT 1",
            (youtube_video_id,),
        ).fetchone()
    if not row:
        return {"ok": False, "error": "no_asset_for_video", "youtube_video_id": youtube_video_id}
    return lineage_for_asset(db, str(row["asset_id"]), root=root)
