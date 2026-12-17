"""Attach sourced POIs to scenes. Famous POI does not auto-KEEP."""

from __future__ import annotations

from typing import Any

from driving_intelligence.memory import DrivingMemory
from driving_intelligence.poi.landmark_matcher import match_scene
from driving_intelligence.poi.poi_knowledge import catalog


def seed_and_resolve(mem: DrivingMemory, scenes: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    pois = catalog()
    for p in pois:
        mem.upsert_poi(p)
    matched_pois: dict[str, dict[str, Any]] = {}
    for sc in scenes:
        hits = match_scene(sc, pois)
        sc["poi_ids"] = [h["poi_id"] for h in hits]
        if hits:
            names = [h["name"] for h in hits]
            sc["landmarks"] = list(dict.fromkeys((sc.get("landmarks") or []) + names))
            # tourism_value from POI visual/tourism priors is CONTEXT not KEEP
            sc["tourism_value"] = max((float(next(p for p in pois if p["poi_id"] == h["poi_id"]).get("tourism_importance") or 0) * 0.5 for h in hits), default=sc.get("tourism_value"))
            sc["narration_value"] = min(1.0, (sc.get("narration_value") or 0.2) + 0.25)
            ev = dict(sc.get("evidence") or {})
            ev["poi_matches"] = hits
            sc["evidence"] = ev
            for h in hits:
                mem.link_scene_poi(sc["scene_id"], h["poi_id"], h["confidence"], h["evidence"])
                matched_pois[h["poi_id"]] = next(p for p in pois if p["poi_id"] == h["poi_id"])
    return scenes, list(matched_pois.values())
