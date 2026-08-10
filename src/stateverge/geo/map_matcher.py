"""Lightweight map matching — GPS + detection candidates → road sequence.

Full OSM graph matching requires downloaded PBF + processed graph (Phase 2+).
This module produces best-effort segments with honest confidence.
"""

from __future__ import annotations

from typing import Any

from stateverge.geo.confidence import band, clamp
from stateverge.geo.tags import normalize_tag

# Rough bbox helpers for NY/NJ (not a substitute for OSM)
_BOROUGH_CENTERS = {
    "Manhattan": (40.7831, -73.9712),
    "Brooklyn": (40.6782, -73.9442),
    "Queens": (40.7282, -73.7949),
    "Bronx": (40.8448, -73.8648),
    "Staten Island": (40.5795, -74.1502),
}


def _nearest_borough(lat: float, lon: float) -> tuple[str, float]:
    best, best_d = "Unknown", 1e9
    for name, (bla, blo) in _BOROUGH_CENTERS.items():
        d = (lat - bla) ** 2 + (lon - blo) ** 2
        if d < best_d:
            best, best_d = name, d
    # crude distance→confidence
    conf = 0.9 if best_d < 0.01 else 0.75 if best_d < 0.04 else 0.55
    return best, conf


def match_asset(
    *,
    asset_id: str,
    duration_sec: float,
    gps_points: list[dict[str, Any]],
    detections: list[dict[str, Any]],
    osm_ready: bool = False,
) -> dict[str, Any]:
    segments: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []

    if len(gps_points) >= 2:
        # continuous-ish GPS
        for i, p in enumerate(gps_points):
            borough, bconf = _nearest_borough(float(p["latitude"]), float(p["longitude"]))
            conf = clamp(max(float(p.get("confidence") or 0.9), 0.95 if osm_ready else 0.9))
            start = float(p.get("timestamp_sec") or 0)
            end = float(gps_points[i + 1]["timestamp_sec"]) if i + 1 < len(gps_points) else max(duration_sec, start + 1)
            segments.append(
                {
                    "asset_id": asset_id,
                    "start_sec": start,
                    "end_sec": end,
                    "country": "United States",
                    "state": "New York",
                    "city": "New York City",
                    "borough": borough,
                    "road": None,
                    "route_number": None,
                    "confidence": conf,
                    "evidence": {"gps": True, "osm_ready": osm_ready},
                }
            )
    elif len(gps_points) == 1:
        p = gps_points[0]
        borough, bconf = _nearest_borough(float(p["latitude"]), float(p["longitude"]))
        # single point: weak for whole video — UNCERTAIN/LIKELY only at start slice
        conf = clamp(min(float(p.get("confidence") or 0.72), 0.72))
        segments.append(
            {
                "asset_id": asset_id,
                "start_sec": 0.0,
                "end_sec": min(60.0, duration_sec or 60.0),
                "country": "United States",
                "state": "New York",
                "city": "New York City",
                "borough": borough,
                "road": None,
                "confidence": conf,
                "evidence": {"gps": "single_point", "note": "not_extrapolated_to_full_duration"},
            }
        )
        evidence.append(
            {
                "asset_id": asset_id,
                "timestamp_sec": 0.0,
                "evidence_type": "single_gps_limit",
                "value": borough,
                "confidence": conf,
                "source": "map_matcher",
                "details": {"note": "single GPS cannot label entire drive"},
            }
        )

    # Detection-driven candidates clustered by type
    roads = [d for d in detections if d.get("detection_type") in ("route_number", "street_sign", "highway_sign")]
    landmarks = [d for d in detections if d.get("detection_type") in ("landmark", "bridge", "tunnel")]
    boroughs = [d for d in detections if d.get("detection_type") == "borough"]

    if roads or landmarks or boroughs:
        # Build sequence sorted by timestamp
        events = sorted(roads + landmarks + boroughs, key=lambda d: float(d.get("timestamp_sec") or 0))
        if not events:
            pass
        else:
            # Create segments between events
            for i, ev in enumerate(events):
                start = float(ev.get("timestamp_sec") or 0)
                end = float(events[i + 1]["timestamp_sec"]) if i + 1 < len(events) else max(duration_sec, start + 30)
                conf = clamp(float(ev.get("confidence") or 0.5))
                # path-only without GPS capped
                if not gps_points:
                    conf = min(conf, 0.74)
                n = normalize_tag(str(ev.get("normalized_text") or ev.get("raw_text") or ""))
                tag = (n or {}).get("tag")
                ttype = (n or {}).get("tag_type")
                seg = {
                    "asset_id": asset_id,
                    "start_sec": start,
                    "end_sec": end,
                    "country": "United States",
                    "state": "New York",
                    "city": "New York City" if ttype in ("borough", "landmark", "highway", "bridge", "tunnel", "road") else None,
                    "borough": tag if ttype == "borough" else None,
                    "road": tag if ttype in ("highway", "road") else None,
                    "route_number": tag if ttype == "highway" else None,
                    "bridge": tag if ttype == "bridge" else None,
                    "tunnel": tag if ttype == "tunnel" else None,
                    "confidence": conf,
                    "evidence": {"detection": ev.get("detection_type"), "text": ev.get("normalized_text")},
                }
                # fill borough from other detections if missing
                if not seg["borough"] and boroughs:
                    bb = normalize_tag(str(boroughs[0].get("normalized_text") or ""))
                    if bb and bb.get("tag_type") == "borough":
                        seg["borough"] = bb["tag"]
                        seg["confidence"] = min(seg["confidence"], float(boroughs[0].get("confidence") or 0.6))
                segments.append(seg)

    if not segments:
        return {
            "segments": [],
            "evidence": evidence,
            "summary": {
                "country": None,
                "state": None,
                "city": None,
                "boroughs": [],
                "primary_route": None,
                "confidence": 0.0,
                "band": "UNKNOWN",
            },
            "geo_status": "UNKNOWN",
        }

    # summary from highest-confidence segment fields
    boroughs_set = sorted({s["borough"] for s in segments if s.get("borough")})
    routes = [s.get("route_number") or s.get("road") for s in segments if s.get("route_number") or s.get("road")]
    primary = routes[0] if routes else None
    confs = [float(s.get("confidence") or 0) for s in segments]
    overall = clamp(sum(confs) / len(confs))
    # continuity penalty if many tiny conflicting boroughs
    if len(boroughs_set) > 3 and not gps_points:
        overall = clamp(overall - 0.15)

    has_place = bool(boroughs_set or primary or any(s.get("bridge") or s.get("tunnel") for s in segments))
    # Without named place entities, never claim CONFIRMED/LIKELY geography
    if not has_place:
        overall = min(overall, 0.44)

    summary = {
        "country": "United States" if has_place and overall >= 0.45 else None,
        "state": "New York" if has_place and overall >= 0.45 else None,
        "city": "New York City" if boroughs_set and overall >= 0.45 else None,
        "boroughs": boroughs_set if overall >= 0.45 else [],
        "primary_route": primary if overall >= 0.65 else None,
        "confidence": overall,
        "band": band(overall),
    }
    # Never emit primary_route as fact if UNCERTAIN
    if overall < 0.65:
        summary["primary_route"] = None

    return {
        "segments": segments,
        "evidence": evidence,
        "summary": summary,
        "geo_status": band(overall),
    }
