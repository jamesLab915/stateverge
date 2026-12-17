"""Geo / place / route enrichment for Editor V2.

Reuses existing geo DB + sidecars + path understanding.
Does NOT train models. Does NOT mutate source media.
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import repo_root
from stateverge.autonomous.understanding import understand_asset
from stateverge.geo.paths import geo_root
from stateverge.geo.understanding_bridge import path_detections

# Plausible NYC / regional route patterns (extensible)
_ROUTE_OK = re.compile(
    r"^(I|US|NY|NJ|PA|CT)-\d{1,3}[A-Z]?$|^(FDR|BQE|LIE|GCP|WSH|Belt)$",
    re.I,
)
_GARBAGE_OCR = re.compile(r"[^A-Za-z0-9\-\s]{2,}|(.)\1{3,}|^\W+$")
_LANDMARK_HINT = re.compile(
    r"bridge|tunnel|square|park|airport|ferry|skyline|waterfront|midtown|dumbo|holland|lincoln|williamsburg|brooklyn|manhattan|queensboro",
    re.I,
)


def _geo_db_path() -> Path:
    return geo_root(repo_root()) / "db" / "geo_index.sqlite"


def _load_sidecar(asset_id: str) -> dict[str, Any] | None:
    p = geo_root(repo_root()) / "sidecars" / f"{asset_id}.geo.json"
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _clean_text(text: str | None) -> str | None:
    if not text:
        return None
    t = str(text).strip()
    if len(t) < 2 or len(t) > 48:
        return None
    if _GARBAGE_OCR.search(t):
        return None
    # reject mostly-consonant OCR junk like "Wn Pe St"
    letters = [c for c in t if c.isalpha()]
    if letters and sum(c.lower() in "aeiou" for c in letters) / len(letters) < 0.12 and len(letters) > 4:
        if not _ROUTE_OK.match(t.replace(" ", "")):
            return None
    return t


def load_geo_evidence(asset_id: str, source: Path | None = None) -> dict[str, Any]:
    """Aggregate place/route evidence from geo DB + sidecar + path metadata."""
    detections: list[dict[str, Any]] = []
    routes: list[dict[str, Any]] = []
    tags: list[dict[str, Any]] = []
    summary: dict[str, Any] = {}

    dbp = _geo_db_path()
    if dbp.is_file():
        conn = sqlite3.connect(str(dbp))
        conn.row_factory = sqlite3.Row
        try:
            for r in conn.execute(
                "SELECT timestamp_sec, detection_type, raw_text, normalized_text, confidence, model "
                "FROM visual_detections WHERE asset_id=? ORDER BY timestamp_sec",
                (asset_id,),
            ):
                text = _clean_text(r["normalized_text"] or r["raw_text"])
                if not text:
                    continue
                dtype = str(r["detection_type"] or "")
                conf = float(r["confidence"] or 0)
                # down-weight implausible short route OCR unless pattern matches
                if dtype == "route_number" and not _ROUTE_OK.match(text.replace(" ", "")):
                    conf *= 0.35
                    if conf < 0.35:
                        continue
                detections.append(
                    {
                        "t": float(r["timestamp_sec"] or 0),
                        "type": dtype,
                        "text": text,
                        "confidence": round(conf, 3),
                        "source": "geo_visual_detections",
                        "model": r["model"],
                    }
                )
            for r in conn.execute(
                "SELECT start_sec, end_sec, country, state, city, borough, neighborhood, "
                "road, route_number, intersection, direction, bridge, tunnel, confidence, evidence_json "
                "FROM route_segments WHERE asset_id=? ORDER BY start_sec",
                (asset_id,),
            ):
                ev = {}
                try:
                    ev = json.loads(r["evidence_json"] or "{}")
                except Exception:
                    ev = {}
                routes.append(
                    {
                        "start": float(r["start_sec"] or 0),
                        "end": float(r["end_sec"] or 0),
                        "country": r["country"],
                        "state": r["state"],
                        "city": r["city"],
                        "borough": r["borough"],
                        "neighborhood": r["neighborhood"],
                        "road": r["road"] or _clean_text(ev.get("text")),
                        "route_number": r["route_number"] or (
                            _clean_text(ev.get("text")) if ev.get("detection") == "route_number" else None
                        ),
                        "intersection": r["intersection"],
                        "direction": r["direction"],
                        "bridge": r["bridge"],
                        "tunnel": r["tunnel"],
                        "confidence": float(r["confidence"] or 0),
                        "source": "geo_route_segments",
                    }
                )
            for r in conn.execute(
                "SELECT tag, tag_type, confidence, source FROM asset_tags WHERE asset_id=?",
                (asset_id,),
            ):
                tags.append(
                    {
                        "tag": r["tag"],
                        "tag_type": r["tag_type"],
                        "confidence": float(r["confidence"] or 0),
                        "source": r["source"] or "geo_tags",
                    }
                )
        finally:
            conn.close()

    sidecar = _load_sidecar(asset_id)
    if sidecar:
        summary = dict(sidecar.get("summary") or {})
        for lm in sidecar.get("landmarks") or []:
            name = _clean_text(lm.get("name"))
            if not name:
                continue
            detections.append(
                {
                    "t": float(lm.get("timestamp_sec") or 0),
                    "type": "landmark",
                    "text": name,
                    "confidence": float(lm.get("confidence") or 0.6),
                    "source": "geo_sidecar",
                }
            )

    # Path / filename understanding (always available, capped confidence)
    if source and source.is_file():
        for d in path_detections(asset_id, source):
            text = _clean_text(d.get("normalized_text") or d.get("raw_text"))
            if not text:
                continue
            detections.append(
                {
                    "t": float(d.get("timestamp_sec") or 0),
                    "type": str(d.get("detection_type") or "place"),
                    "text": text,
                    "confidence": float(d.get("confidence") or 0.5),
                    "source": "path_metadata",
                }
            )
        u = understand_asset(source, {})
        summary.setdefault("path_route_nodes", (u.get("route") or {}).get("nodes") or [])
        summary.setdefault("path_boroughs", [x.get("label") for x in (u.get("boroughs") or [])])
        summary.setdefault("path_locations", [x.get("label") for x in (u.get("locations") or [])])
        summary.setdefault("path_roads", [x.get("label") for x in (u.get("roads") or [])])

    return {
        "asset_id": asset_id,
        "summary": summary,
        "detections": detections,
        "routes": routes,
        "tags": tags,
        "sources_used": sorted(
            {
                *(d.get("source") for d in detections if d.get("source")),
                *(("geo_route_segments",) if routes else ()),
                *(("geo_tags",) if tags else ()),
                *(("geo_sidecar",) if sidecar else ()),
            }
        ),
    }


def enrich_segment(seg: dict[str, Any], evidence: dict[str, Any]) -> dict[str, Any]:
    """Attach place/route fields for one Scene DNA segment."""
    mid = (float(seg.get("start_time") or 0) + float(seg.get("end_time") or 0)) / 2.0
    out = dict(seg)

    # route segment covering midpoint
    best_route = None
    for r in evidence.get("routes") or []:
        if float(r.get("start") or 0) <= mid <= float(r.get("end") or 0):
            if best_route is None or float(r.get("confidence") or 0) > float(best_route.get("confidence") or 0):
                best_route = r

    nearby = [
        d
        for d in (evidence.get("detections") or [])
        if abs(float(d.get("t") or 0) - mid) <= 45.0
    ]
    nearby.sort(key=lambda d: float(d.get("confidence") or 0), reverse=True)

    route_hits = [d for d in nearby if d.get("type") in ("route_number", "road") or _ROUTE_OK.match(str(d.get("text") or ""))]
    place_hits = [
        d
        for d in nearby
        if d.get("type") in ("landmark", "borough", "place", "location")
        or _LANDMARK_HINT.search(str(d.get("text") or ""))
    ]

    summary = evidence.get("summary") or {}
    borough = (
        (best_route or {}).get("borough")
        or out.get("borough")
        or (summary.get("path_boroughs") or [None])[0]
    )
    route = (
        (best_route or {}).get("route_number")
        or (best_route or {}).get("road")
        or (route_hits[0]["text"] if route_hits else None)
        or out.get("route")
        or out.get("road_name")
    )
    if not route and summary.get("path_roads"):
        route = summary["path_roads"][0]
    landmarks = []
    for d in place_hits[:4]:
        landmarks.append(d["text"])
    if summary.get("path_locations"):
        for x in summary["path_locations"][:2]:
            if x and x not in landmarks:
                landmarks.append(x)

    bridge = (best_route or {}).get("bridge")
    tunnel = (best_route or {}).get("tunnel")
    for d in nearby:
        t = str(d.get("text") or "").lower()
        if "bridge" in t:
            bridge = bridge or d["text"]
        if "tunnel" in t:
            tunnel = tunnel or d["text"]

    confs = [float(x.get("confidence") or 0) for x in nearby[:5]]
    if best_route:
        confs.append(float(best_route.get("confidence") or 0))
    geo_conf = max(confs) if confs else float(out.get("geo_confidence") or 0)
    if summary.get("confidence"):
        geo_conf = max(geo_conf, float(summary["confidence"]) * 0.9)

    scene = out.get("scene_type") or "street"
    if bridge:
        scene = "bridge"
    elif tunnel:
        scene = "tunnel"
    elif route and any(k in str(route).upper() for k in ("I-", "HWY", "EXP", "PKWY", "FDR", "BQE", "LIE")):
        scene = "highway"

    location_parts = [p for p in [borough, route, (landmarks[0] if landmarks else None)] if p]

    out.update(
        {
            "borough": borough or out.get("borough"),
            "road_name": (best_route or {}).get("road") or out.get("road_name") or route,
            "route": route or out.get("route"),
            "direction": (best_route or {}).get("direction") or out.get("direction"),
            "landmarks": ", ".join(landmarks) if landmarks else out.get("landmarks"),
            "location": " · ".join(str(x) for x in location_parts) if location_parts else out.get("location"),
            "bridge": bridge,
            "tunnel": tunnel,
            "geo_confidence": round(geo_conf, 3),
            "scene_type": scene if scene in {
                "road", "highway", "street", "bridge", "tunnel", "intersection",
                "traffic", "parking", "skyline", "water", "city", "suburb",
            } else out.get("scene_type"),
            "ocr_evidence": ", ".join(d["text"] for d in nearby[:5]) or out.get("ocr_evidence"),
            "place_evidence": {
                "route_hits": route_hits[:5],
                "place_hits": place_hits[:5],
                "route_segment": best_route,
                "sources": evidence.get("sources_used") or [],
            },
        }
    )
    return out


def enrich_segments(segments: list[dict[str, Any]], evidence: dict[str, Any]) -> list[dict[str, Any]]:
    return [enrich_segment(s, evidence) for s in segments]


def build_route_summary(evidence: dict[str, Any], segments: list[dict[str, Any]]) -> dict[str, Any]:
    """Human-readable route / place summary for reports + EDIT_MAP."""
    places = []
    routes = []
    for s in segments:
        if s.get("route") and s["route"] not in routes:
            routes.append(s["route"])
        if s.get("borough") and s["borough"] not in places:
            places.append(s["borough"])
        for part in str(s.get("landmarks") or "").split(","):
            p = part.strip()
            if p and p not in places:
                places.append(p)
    return {
        "routes_seen": routes[:20],
        "places_seen": places[:20],
        "geo_sources": evidence.get("sources_used") or [],
        "detection_count": len(evidence.get("detections") or []),
        "route_segment_count": len(evidence.get("routes") or []),
        "note": "Reuses geo DB + path metadata; OSM map-match NOT AVAILABLE until PBF installed",
    }


def write_route_map_artifact(asset_id: str, evidence: dict[str, Any], summary: dict[str, Any], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "route_place_map.json"
    payload = {
        "asset_id": asset_id,
        "summary": summary,
        "evidence": {
            "tags": evidence.get("tags") or [],
            "routes": evidence.get("routes") or [],
            "detections": (evidence.get("detections") or [])[:200],
            "sources_used": evidence.get("sources_used") or [],
        },
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path
