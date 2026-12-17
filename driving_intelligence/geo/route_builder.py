"""Build ROUTE_TIMELINE v3 from scenes + geo. Supports video→timeline and route→video."""

from __future__ import annotations

import hashlib
from typing import Any

from driving_intelligence.schemas import NO_GPS, UNKNOWN, RouteSegment, RouteTimeline


def build_route(video_id: str, source_path: str, scenes: list[dict[str, Any]], gps_status: str) -> dict[str, Any]:
    rid = "rt_" + hashlib.sha1(video_id.encode()).hexdigest()[:12]
    # Prefer existing editor timeline if we can map labels from scenes
    segs: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for sc in scenes:
        label = _label(sc)
        if cur and cur["to_location"] == label and abs(float(sc["start_time"]) - float(cur["end_time"])) <= 2.0:
            cur["end_time"] = float(sc["end_time"])
            cur["duration"] = round(cur["end_time"] - cur["start_time"], 3)
            cur["confidence"] = max(float(cur["confidence"]), float(sc.get("confidence") or 0))
            if sc.get("poi_ids"):
                cur["poi_passed"] = list(dict.fromkeys((cur.get("poi_passed") or []) + list(sc.get("poi_ids") or [])))
            continue
        if cur:
            segs.append(cur)
        cur = RouteSegment(
            route_id=rid,
            segment_id=f"{rid}_{len(segs):03d}",
            start_time=float(sc.get("start_time") or 0),
            end_time=float(sc.get("end_time") or 0),
            from_location=label,
            to_location=label,
            road_name=sc.get("road_name"),
            direction=sc.get("direction"),
            duration=float(sc.get("duration") or 0),
            poi_passed=list(sc.get("poi_ids") or []),
            visual_summary=sc.get("scene_description"),
            confidence=float(sc.get("confidence") or 0),
            evidence={
                "kind": (sc.get("evidence") or {}).get("kind") or "UNKNOWN",
                "gps_status": gps_status,
                "scene_id": sc.get("scene_id"),
            },
        ).to_dict()
    if cur:
        segs.append(cur)

    # stitch from→to across adjacent different labels
    for i, seg in enumerate(segs):
        if i + 1 < len(segs):
            seg["to_location"] = segs[i + 1]["from_location"]

    known = sum(s["duration"] for s in segs if s.get("from_location") not in (None, UNKNOWN))
    total = sum(s["duration"] for s in segs) or 1.0
    tl = RouteTimeline(
        route_id=rid,
        video_id=video_id,
        source_path=source_path,
        segments=segs,
        unknown_pct=round(100.0 * (1.0 - known / total), 2),
        known_pct=round(100.0 * known / total, 2),
        gps_status=gps_status or NO_GPS,
        confidence=max((float(s.get("confidence") or 0) for s in segs), default=0.0),
        evidence={"n_segments": len(segs), "builder": "route_builder_v3"},
    ).to_dict()
    return tl


def _label(sc: dict[str, Any]) -> str:
    for key in ("bridge", "tunnel", "neighborhood", "road_name", "borough", "city"):
        v = sc.get(key)
        if v and str(v) not in (UNKNOWN, "", "None"):
            return str(v)
    lms = sc.get("landmarks") or []
    if lms:
        return str(lms[0])
    return UNKNOWN


def videos_for_route_query(routes: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
    q = query.lower().strip()
    hits = []
    for rt in routes:
        blob = " ".join(
            [
                str(rt.get("route_id") or ""),
                " ".join(str(s.get("from_location") or "") for s in rt.get("segments") or []),
                " ".join(str(s.get("road_name") or "") for s in rt.get("segments") or []),
            ]
        ).lower()
        if q in blob:
            hits.append({"video_id": rt.get("video_id"), "route_id": rt.get("route_id"), "reason": "label_match"})
    return hits
