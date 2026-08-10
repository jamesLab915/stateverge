"""Write geo sidecar JSON (derived only)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import repo_root
from stateverge.geo import GEO_VERSION
from stateverge.geo.paths import ensure_geo_dirs
from stateverge.geo.safety import assert_derived_output
from stateverge.geo.tags import tags_from_summary


def write_sidecar(
    *,
    asset_id: str,
    source: Path,
    summary: dict[str, Any],
    timeline: list[dict[str, Any]],
    detections: list[dict[str, Any]],
    evidence: list[dict[str, Any]],
) -> Path:
    root = repo_root()
    g = ensure_geo_dirs(root)
    path = g / "sidecars" / f"{asset_id}.geo.json"
    assert_derived_output(source, path, repo=root)
    landmarks = [
        {
            "name": d.get("normalized_text"),
            "timestamp_sec": d.get("timestamp_sec"),
            "confidence": d.get("confidence"),
        }
        for d in detections
        if d.get("detection_type") in ("landmark", "bridge", "tunnel")
    ]
    tags = tags_from_summary(summary, confidence=float(summary.get("confidence") or 0), source="geo_understand")
    payload = {
        "asset_id": asset_id,
        "source": str(source),
        "geo_version": GEO_VERSION,
        "summary": summary,
        "timeline": [
            {
                "start": s.get("start_sec"),
                "end": s.get("end_sec"),
                "borough": s.get("borough"),
                "road": s.get("road") or s.get("route_number"),
                "direction": s.get("direction"),
                "bridge": s.get("bridge"),
                "tunnel": s.get("tunnel"),
                "confidence": s.get("confidence"),
            }
            for s in timeline
        ],
        "landmarks": landmarks,
        "tags": tags,
        "evidence": evidence[:50],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path
