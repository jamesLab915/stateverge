"""Scene DNA builder — reuse geo/understanding; persist editable segment features."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from stateverge.autonomous.media_probe import asset_id_for, classify_content, probe
from stateverge.autonomous.understanding import understand_asset
from stateverge.editor import EDITOR_VERSION
from stateverge.editor.config import load_editor_config, artifacts_dir
from stateverge.editor.db import EditorDB
from stateverge.editor.interest_score import interest_score
from stateverge.editor.motion_analyzer import estimate_motion
from stateverge.editor.scene_segmenter import segment_timeline
from stateverge.editor.visual_quality import sample_segment_quality
from stateverge.geo.paths import geo_root
from stateverge.editor.geo_enrichment import (
    load_geo_evidence,
    enrich_segments,
    build_route_summary,
    write_route_map_artifact,
)


SCENE_TYPES = {
    "road", "highway", "street", "bridge", "tunnel", "intersection",
    "traffic", "parking", "skyline", "water", "city", "suburb",
}


def _load_geo_sidecar(asset_id: str) -> dict[str, Any] | None:
    p = geo_root() / "sidecars" / f"{asset_id}.geo.json"
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def _geo_at(sidecar: dict[str, Any] | None, t: float) -> dict[str, Any]:
    if not sidecar:
        return {}
    best = None
    for row in sidecar.get("timeline") or []:
        a = float(row.get("start") or 0)
        b = float(row.get("end") or a)
        if a <= t <= b or (best is None and a <= t):
            best = row
            if a <= t <= b:
                break
    if not best:
        return {
            "geo_confidence": float((sidecar.get("summary") or {}).get("confidence") or 0),
            "borough": (sidecar.get("summary") or {}).get("borough"),
            "route": (sidecar.get("summary") or {}).get("route"),
        }
    landmarks = []
    for lm in sidecar.get("landmarks") or []:
        ts = float(lm.get("timestamp_sec") or -1)
        if abs(ts - t) <= 15:
            landmarks.append(str(lm.get("name") or ""))
    scene = "street"
    if best.get("bridge"):
        scene = "bridge"
    elif best.get("tunnel"):
        scene = "tunnel"
    elif best.get("road") and any(x in str(best.get("road")).upper() for x in ("I-", "HWY", "EXP", "PKWY", "FDR", "BQE")):
        scene = "highway"
    return {
        "geo_confidence": float(best.get("confidence") or 0),
        "borough": best.get("borough"),
        "road_name": best.get("road"),
        "route": best.get("road"),
        "direction": best.get("direction"),
        "landmarks": ", ".join(x for x in landmarks if x) or None,
        "scene_type": scene,
        "location": best.get("borough") or best.get("road"),
        "ocr_evidence": None,  # referenced via geo detections if present
    }


def _infer_scene_type(path: Path, understanding: dict[str, Any], geo: dict[str, Any], content: str) -> str:
    if geo.get("scene_type") in SCENE_TYPES:
        return str(geo["scene_type"])
    blob = str(path).lower() + " " + content
    for roads in understanding.get("roads") or []:
        lab = str(roads.get("label") or "").lower()
        if "bridge" in lab:
            return "bridge"
        if "tunnel" in lab:
            return "tunnel"
        if any(x in lab for x in ("fdr", "bqe", "parkway", "expressway", "highway")):
            return "highway"
    if "skyline" in blob:
        return "skyline"
    if "ferry" in blob or "water" in blob:
        return "water"
    if content.startswith("highway"):
        return "highway"
    if "night" in content or any(t.get("label") == "night" for t in understanding.get("time_of_day") or []):
        return "city"
    return "street"


def build_scene_dna(
    path: Path,
    *,
    sample_frames: bool = True,
    frame_stride: int = 3,
    use_pyscene: bool = False,
    cfg: dict[str, Any] | None = None,
    db: EditorDB | None = None,
) -> dict[str, Any]:
    """
    Analyze once → permanent Scene DNA.
    Never mutates source. Reuses geo sidecar + understanding when present.
    """
    cfg = cfg or load_editor_config()
    path = Path(path)
    if not path.is_file():
        return {"ok": False, "error_code": "SOURCE_MISSING", "path": str(path)}

    aid = asset_id_for(path)
    pr = probe(path)
    if not pr.get("probe_ok"):
        return {"ok": False, "error_code": "PROBE_FAILED", "asset_id": aid, "path": str(path)}

    duration = float(pr["duration_sec"])
    understanding = understand_asset(path, pr)
    content = classify_content(pr, path)
    sidecar = _load_geo_sidecar(aid)

    segs = segment_timeline(
        duration,
        path=path,
        window_sec=float(cfg.get("window_sec", 5)),
        min_seg=float(cfg.get("min_segment_sec", 2)),
        max_seg=float(cfg.get("max_segment_sec", 30)),
        use_pyscene=use_pyscene,
    )

    cache = Path(cfg.get("paths", {}).get("cache_root") or "data/editor_v2/cache")
    if not cache.is_absolute():
        from stateverge.autonomous.config import repo_root
        cache = repo_root() / cache
    cache.mkdir(parents=True, exist_ok=True)

    day_night = "day"
    tod = understanding.get("time_of_day") or []
    if tod:
        day_night = str(tod[0].get("label") or "day")
    elif (pr.get("hints") or {}).get("night"):
        day_night = "night"
    weather = None
    if understanding.get("weather"):
        weather = understanding["weather"][0].get("label")
    elif (pr.get("hints") or {}).get("rain"):
        weather = "rain"

    borough_default = None
    if understanding.get("boroughs"):
        borough_default = understanding["boroughs"][0].get("label")

    rows: list[dict[str, Any]] = []
    for i, seg in enumerate(segs):
        mid = (seg["start_time"] + seg["end_time"]) / 2
        geo = _geo_at(sidecar, mid)
        scene_type = _infer_scene_type(path, understanding, geo, content)
        motion = estimate_motion(duration=seg["duration"], scene_type=scene_type, geo_road=geo.get("road_name"))

        if sample_frames and (i % max(1, frame_stride) == 0):
            vq = sample_segment_quality(path, aid, seg["start_time"], seg["end_time"], cache)
        else:
            vq = {
                "sharpness": 60.0, "blur": 40.0, "exposure": 60.0,
                "darkness": 35.0 if day_night != "night" else 55.0,
                "shake": 22.0, "visual_quality": 58.0,
            }

        row: dict[str, Any] = {
            "video_id": aid,
            "asset_id": aid,
            "segment_id": seg["segment_id"],
            "start_time": seg["start_time"],
            "end_time": seg["end_time"],
            "duration": seg["duration"],
            **vq,
            **motion,
            "scene_type": scene_type,
            "weather": weather,
            "day_night": day_night,
            "geo_confidence": geo.get("geo_confidence") or understanding.get("overall_location_confidence") or 0,
            "location": geo.get("location") or borough_default,
            "borough": geo.get("borough") or borough_default,
            "road_name": geo.get("road_name"),
            "route": geo.get("route") or (", ".join(understanding.get("route", {}).get("nodes") or []) or None),
            "direction": geo.get("direction"),
            "ocr_evidence": geo.get("ocr_evidence"),
            "landmarks": geo.get("landmarks"),
            "duplicate_similarity": 0.0,
            "model_version": cfg.get("model_version") or EDITOR_VERSION,
            "features": {"content_class": content, "geo_reused": sidecar is not None},
        }
        row.update(interest_score(row))
        rows.append(row)

    # Enrich with geo DB + path place/route evidence (reuse, no retrain)
    evidence = load_geo_evidence(aid, path)
    rows = enrich_segments(rows, evidence)
    for row in rows:
        # refresh interest after place/route attach
        row.update(interest_score(row))
        feats = dict(row.get("features") or {})
        feats["geo_sources"] = evidence.get("sources_used") or []
        row["features"] = feats

    # simple duplicate similarity vs previous visual_quality
    for i in range(1, len(rows)):
        prev, cur = rows[i - 1], rows[i]
        if prev.get("scene_type") == cur.get("scene_type"):
            diff = abs(float(prev.get("visual_quality") or 0) - float(cur.get("visual_quality") or 0))
            cur["duplicate_similarity"] = round(max(0.0, 90 - diff * 2), 2)

    route_summary = build_route_summary(evidence, rows)
    out_dir = artifacts_dir(aid, cfg)
    route_map_path = write_route_map_artifact(aid, evidence, route_summary, out_dir)

    dna = {
        "schema": "SCENE_DNA_v1",
        "asset_id": aid,
        "source": str(path.resolve()),
        "duration_sec": duration,
        "probe": {k: pr[k] for k in ("width", "height", "fps", "codec", "duration_sec") if k in pr},
        "understanding_reused": True,
        "geo_sidecar_reused": sidecar is not None,
        "geo_db_reused": bool(evidence.get("routes") or evidence.get("detections") or evidence.get("tags")),
        "route_place_summary": route_summary,
        "model_version": cfg.get("model_version") or EDITOR_VERSION,
        "segments": rows,
        "segment_count": len(rows),
    }

    dna_path = out_dir / "scene_dna.json"
    dna_path.write_text(json.dumps(dna, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    edb = db or EditorDB()
    edb.replace_dna(aid, rows)

    return {
        "ok": True,
        "asset_id": aid,
        "dna_path": str(dna_path),
        "route_map_path": str(route_map_path),
        "route_place_summary": route_summary,
        "dna": dna,
    }
