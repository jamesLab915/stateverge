"""Human correction learning — collect only (no online training)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from stateverge.editor.db import EditorDB


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def record_human_override(
    *,
    asset_id: str,
    segment_id: str,
    ai_decision: str,
    human_decision: str,
    model_version: str,
    features: dict[str, Any] | None = None,
    opening_ai: str | None = None,
    opening_human: str | None = None,
) -> dict[str, Any]:
    db = EditorDB()
    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO editor_decisions(asset_id, segment_id, model_version, ai_decision, human_decision, features_json, created_at)
            VALUES(?,?,?,?,?,?,?)
            """,
            (
                asset_id,
                segment_id,
                model_version,
                ai_decision,
                human_decision,
                json.dumps(features or {}),
                _utc(),
            ),
        )
        payload = {
            "ai_decision": ai_decision,
            "human_decision": human_decision,
            "opening_ai": opening_ai,
            "opening_human": opening_human,
        }
        conn.execute(
            """
            INSERT INTO editor_feedback(asset_id, segment_id, feedback_type, payload_json, created_at)
            VALUES(?,?,?,?,?)
            """,
            (asset_id, segment_id, "human_override", json.dumps(payload), _utc()),
        )
        conn.commit()
    return {"ok": True, "recorded": True, "online_training": False}
