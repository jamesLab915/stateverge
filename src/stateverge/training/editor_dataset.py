"""Build preference dataset from editor_decisions (offline)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from stateverge.editor.db import EditorDB


def export_dataset(out_path: Path) -> dict[str, Any]:
    db = EditorDB()
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT asset_id, segment_id, model_version, ai_decision, human_decision, features_json, created_at FROM editor_decisions ORDER BY id"
        ).fetchall()
    samples = []
    for r in rows:
        samples.append(
            {
                "asset_id": r["asset_id"],
                "segment_id": r["segment_id"],
                "model_version": r["model_version"],
                "ai_decision": r["ai_decision"],
                "human_decision": r["human_decision"],
                "features": json.loads(r["features_json"] or "{}"),
                "created_at": r["created_at"],
                "label": r["human_decision"] or r["ai_decision"],
            }
        )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps({"schema": "editor_preference_v1", "samples": samples}, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "count": len(samples), "path": str(out_path), "online_training": False}
