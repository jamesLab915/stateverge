"""Map YouTube retention back to Scene DNA segments (interface; reuse analytics when present)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from stateverge.editor.db import EditorDB


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def map_retention_to_segments(
    *,
    asset_id: str,
    youtube_video_id: str,
    retention_curve: list[dict[str, Any]] | None,
    segments: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    retention_curve items: {t_sec, retention} if available.
    Does NOT auto-change production rules — evidence collection only.
    """
    if not retention_curve:
        return {
            "ok": False,
            "error_code": "RETENTION_UNAVAILABLE",
            "note": "Enable YouTube Analytics API or pass curve; interface ready",
            "auto_rule_change": False,
        }

    db = EditorDB()
    rows = []
    for seg in segments:
        a, b = float(seg["start_time"]), float(seg["end_time"])
        pts = [p for p in retention_curve if a <= float(p.get("t_sec") or 0) <= b]
        if not pts:
            continue
        vals = [float(p.get("retention") or 0) for p in pts]
        avg = sum(vals) / len(vals)
        drop = max(0.0, vals[0] - vals[-1]) if len(vals) >= 2 else 0.0
        spike = max(0.0, max(vals) - avg)
        row = {
            "segment_id": seg.get("segment_id"),
            "retention_30s": vals[0] if a < 30 else None,
            "relative_retention": avg,
            "retention_drop": drop,
            "retention_spike": spike,
            "watch_duration": b - a,
        }
        rows.append(row)
        with db.connect() as conn:
            conn.execute(
                """
                INSERT INTO scene_performance(
                  asset_id, segment_id, youtube_video_id, retention_30s, relative_retention,
                  retention_drop, retention_spike, watch_duration, created_at
                ) VALUES(?,?,?,?,?,?,?,?,?)
                """,
                (
                    asset_id,
                    row["segment_id"],
                    youtube_video_id,
                    row["retention_30s"],
                    row["relative_retention"],
                    row["retention_drop"],
                    row["retention_spike"],
                    row["watch_duration"],
                    _utc(),
                ),
            )
            conn.commit()

    return {
        "ok": True,
        "mapped": len(rows),
        "rows": rows,
        "auto_rule_change": False,
        "min_videos_for_rule_change": 5,
        "note": "Collect only until multi-video evidence exists",
    }
