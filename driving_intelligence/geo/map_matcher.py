"""Wrap existing map_matcher; optional OSMnx if installed."""

from __future__ import annotations

from typing import Any


def map_match(asset_id: str, duration_sec: float, gps_points: list[dict[str, Any]], detections: list | None = None) -> dict[str, Any]:
    try:
        from stateverge.geo.map_matcher import match_asset

        return match_asset(
            asset_id=asset_id,
            duration_sec=duration_sec,
            gps_points=gps_points,
            detections=detections or [],
            osm_ready=_osmnx_ready(),
        )
    except Exception as exc:
        return {"ok": False, "error": repr(exc), "segments": []}


def _osmnx_ready() -> bool:
    try:
        import osmnx  # noqa: F401

        return True
    except Exception:
        return False
