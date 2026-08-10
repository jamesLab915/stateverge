"""Bridge existing autonomous understanding heuristics into geo detections."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from stateverge.autonomous.understanding import understand_asset
from stateverge.geo.tags import normalize_tag


def path_detections(asset_id: str, source_path: Path) -> list[dict[str, Any]]:
    u = understand_asset(source_path, {})
    dets: list[dict[str, Any]] = []
    for group, dtype in (
        ("locations", "landmark"),
        ("roads", "route_number"),
        ("boroughs", "borough"),
    ):
        for item in u.get(group) or []:
            label = str(item.get("label") or "")
            conf = float(item.get("confidence") or 0.5)
            # path evidence is capped — never pretend GPS certainty
            conf = min(conf, 0.74)
            n = normalize_tag(label)
            dets.append(
                {
                    "asset_id": asset_id,
                    "timestamp_sec": 0.0,
                    "detection_type": dtype if not n else n.get("tag_type") or dtype,
                    "raw_text": label,
                    "normalized_text": (n or {}).get("tag") or label,
                    "confidence": conf,
                    "frame_path": None,
                    "model": "path_metadata_v1",
                    "metadata": {"source": "path_metadata", "understanding": True},
                }
            )
    return dets
