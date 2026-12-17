"""timestamp + lat/lon/heading → road context. GEO is context, never auto-KEEP."""

from __future__ import annotations

from typing import Any

from driving_intelligence.geo.mapillary_adapter import extract_points, point_at
from driving_intelligence.geo.osm_enricher import enrich_point
from driving_intelligence.schemas import NO_GPS

# Import existing matcher for GPS sequences
try:
    from stateverge.geo.map_matcher import match_asset
except Exception:  # pragma: no cover
    match_asset = None  # type: ignore


def resolve_video(video_path, *, video_id: str, duration_sec: float) -> dict[str, Any]:
    gps = extract_points(video_path)
    points = gps.get("points") or []
    matched: dict[str, Any] = {}
    if match_asset and points:
        try:
            matched = match_asset(
                asset_id=video_id,
                duration_sec=duration_sec,
                gps_points=points,
                detections=[],
                osm_ready=False,
            )
        except Exception as exc:
            matched = {"error": repr(exc)}

    osm_samples: list[dict[str, Any]] = []
    if points:
        # sample a few points to avoid hammering Nominatim
        step = max(1, len(points) // 8)
        for p in points[::step][:8]:
            osm_samples.append(enrich_point(float(p["latitude"]), float(p["longitude"])))

    return {
        "gps": gps,
        "gps_status": gps.get("status") or NO_GPS,
        "matched": matched,
        "osm_samples": osm_samples,
        "note": "geo is context only; never forces KEEP",
    }


def resolve_timestamp(gps: dict[str, Any], t: float) -> dict[str, Any]:
    pts = gps.get("points") or []
    p = point_at(pts, t)
    if not p:
        return {"status": NO_GPS, "latitude": None, "longitude": None}
    extra = enrich_point(float(p["latitude"]), float(p["longitude"]))
    out = dict(p)
    out.update({k: v for k, v in extra.items() if v is not None})
    out["status"] = gps.get("status")
    return out
