"""Match scenes to POI catalog using GPS radius and OCR/text — never by fame alone."""

from __future__ import annotations

import math
from typing import Any

from driving_intelligence.poi.poi_knowledge import catalog


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def match_scene(scene: dict[str, Any], pois: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    pois = pois or catalog()
    hits: list[dict[str, Any]] = []
    lat, lon = scene.get("latitude"), scene.get("longitude")
    blob = " ".join(
        [
            " ".join(scene.get("ocr_text") or []),
            " ".join(scene.get("road_signs") or []),
            " ".join(scene.get("landmarks") or []),
            str(scene.get("road_name") or ""),
            str(scene.get("bridge") or ""),
            str(scene.get("tunnel") or ""),
            str(scene.get("scene_description") or ""),
        ]
    ).lower()

    for poi in pois:
        reasons: list[str] = []
        conf = 0.0
        if lat is not None and lon is not None and poi.get("latitude") and poi.get("longitude"):
            d = _haversine_m(float(lat), float(lon), float(poi["latitude"]), float(poi["longitude"]))
            radius = 350 if poi.get("category") in ("bridge", "tunnel") else 220
            if d <= radius:
                reasons.append(f"gps_radius_m={round(d, 1)}")
                conf = max(conf, 0.82 if d < 120 else 0.65)
        names = [poi["name"], *(poi.get("alternate_names") or [])]
        for nm in names:
            if nm and nm.lower() in blob:
                reasons.append(f"text_match:{nm}")
                conf = max(conf, 0.7)
                break
        if reasons:
            hits.append({
                "poi_id": poi["poi_id"],
                "name": poi["name"],
                "confidence": round(conf, 3),
                "evidence": {"kind": "REAL_SIGNAL" if any(r.startswith("gps") for r in reasons) else "HEURISTIC", "reasons": reasons},
            })
    hits.sort(key=lambda x: -x["confidence"])
    return hits
