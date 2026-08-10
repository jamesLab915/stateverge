"""Per-asset geo_understand pipeline — source READ-ONLY."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import repo_root
from stateverge.geo import PIPELINE_VERSION
from stateverge.geo.confidence import band
from stateverge.geo.db import GeoDB
from stateverge.geo.identity import asset_id_for, sha256_fast
from stateverge.geo.logging_util import geo_log
from stateverge.geo.map_manager import MapManager
from stateverge.geo.map_matcher import match_asset
from stateverge.geo.metadata import extract_metadata
from stateverge.geo.paths import ensure_geo_dirs
from stateverge.geo.route_inference import enforce_continuity, merge_adjacent
from stateverge.geo.safety import SourceSafetyError, assert_unchanged, fingerprint_source
from stateverge.geo.sampler import sample_frames
from stateverge.geo.sidecar import write_sidecar
from stateverge.geo.tags import tags_from_summary
from stateverge.geo.vision import detect_from_frames


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_cfg() -> dict[str, Any]:
    p = repo_root() / "config" / "geo" / "geo_v1.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}


def should_skip(db: GeoDB, path: Path, *, force: bool, pipeline_version: str) -> bool:
    if force:
        return False
    row = db.get_by_path(str(path.resolve()))
    if not row:
        return False
    try:
        st = path.stat()
    except OSError:
        return False
    if int(row.get("file_size") or 0) != int(st.st_size):
        return False
    if abs(float(row.get("mtime") or 0) - float(st.st_mtime)) > 0.5:
        return False
    if str(row.get("pipeline_version") or "") != pipeline_version:
        return False
    if str(row.get("scan_status") or "") == "DONE" and str(row.get("geo_status") or "") not in ("", "FAILED"):
        return True
    return False


def process_asset(
    path: Path,
    *,
    db: GeoDB | None = None,
    force: bool = False,
    dry_run: bool = False,
    enable_ocr: bool = True,
    sample: bool = True,
) -> dict[str, Any]:
    cfg = _load_cfg()
    ensure_geo_dirs()
    pipeline_version = str(cfg.get("pipeline_version") or PIPELINE_VERSION)
    db = db or GeoDB(repo_root() / str(cfg.get("db_path") or "data/geo/db/geo_index.sqlite"))
    path = path.resolve()
    if not path.is_file():
        return {"ok": False, "error": "not_a_file", "path": str(path)}

    aid = asset_id_for(path)
    geo_log(f"GEO asset={aid} SCAN path={path}")

    if should_skip(db, path, force=force, pipeline_version=pipeline_version):
        geo_log(f"GEO asset={aid} SKIP")
        return {"ok": True, "asset_id": aid, "skipped": True, "geo_status": (db.get_asset(aid) or {}).get("geo_status")}

    before = fingerprint_source(path)
    t0 = time.time()

    if dry_run:
        return {"ok": True, "asset_id": aid, "dry_run": True, "path": str(path)}

    try:
        geo_log(f"GEO asset={aid} METADATA")
        meta = extract_metadata(path)
        probe = meta.get("probe") or {}
        gps = meta.get("gps_points") or []
        geo_log(f"GEO asset={aid} GPS gps={len(gps)}")

        frames: list[dict[str, Any]] = []
        if sample:
            interval = float((cfg.get("sampler") or {}).get("interval_sec") or 15)
            max_w = int((cfg.get("sampler") or {}).get("max_width") or 1280)
            max_f = int((cfg.get("sampler") or {}).get("max_frames_per_asset") or 120)
            # Skip heavy sampling for very short clips
            dur = float(probe.get("duration_sec") or 0)
            if dur >= 30:
                frames = sample_frames(
                    path, aid, duration_sec=dur, interval_sec=interval, max_width=max_w, max_frames=max_f
                )

        geo_log(f"GEO asset={aid} OCR frames={len(frames)}")
        detections = detect_from_frames(aid, frames, source_path=path, enable_ocr=enable_ocr)
        geo_log(f"GEO asset={aid} OCR ocr={len(detections)}")

        mm = MapManager(cfg, db=db)
        osm_ready = any(v.get("installed") for v in mm.list_regions().values())

        geo_log(f"GEO asset={aid} MAP_MATCH")
        matched = match_asset(
            asset_id=aid,
            duration_sec=float(probe.get("duration_sec") or 0),
            gps_points=gps,
            detections=detections,
            osm_ready=osm_ready,
        )
        segments = enforce_continuity(matched.get("segments") or [])
        segments = merge_adjacent(segments)
        summary = matched.get("summary") or {}
        # recompute band after continuity
        if segments:
            confs = [float(s.get("confidence") or 0) for s in segments]
            summary["confidence"] = sum(confs) / len(confs)
            summary["band"] = band(float(summary["confidence"]))
            if summary["confidence"] < 0.65:
                summary["primary_route"] = None
        geo_status = str(summary.get("band") or matched.get("geo_status") or "UNKNOWN")

        geo_log(f"GEO asset={aid} ROUTE")
        sidecar = write_sidecar(
            asset_id=aid,
            source=path,
            summary=summary,
            timeline=segments,
            detections=detections,
            evidence=(meta.get("evidence") or []) + (matched.get("evidence") or []),
        )

        # persist — commit immediately
        st = path.stat()
        db.clear_asset_derived(aid)
        db.upsert_asset(
            {
                "asset_id": aid,
                "source_path": str(path),
                "file_name": path.name,
                "file_size": int(st.st_size),
                "mtime": float(st.st_mtime),
                "duration": float(probe.get("duration_sec") or 0),
                "width": probe.get("width"),
                "height": probe.get("height"),
                "fps": probe.get("fps"),
                "codec": probe.get("codec"),
                "creation_time": meta.get("creation_time"),
                "sha256_fast": sha256_fast(path),
                "scan_status": "DONE",
                "geo_status": geo_status,
                "last_scanned_at": _utc(),
                "pipeline_version": pipeline_version,
                "confidence": summary.get("confidence"),
                "sidecar_path": str(sidecar),
                "meta": {"summary": summary},
            }
        )
        for p in gps:
            p = dict(p)
            p["asset_id"] = aid
        db.insert_gps(gps)
        db.insert_detections(detections)
        db.insert_segments(segments)
        tags = tags_from_summary(summary, confidence=float(summary.get("confidence") or 0), source="geo_understand")
        db.insert_tags(aid, tags)
        ev_rows = []
        for e in (meta.get("evidence") or []) + (matched.get("evidence") or []):
            e = dict(e)
            e["asset_id"] = aid
            ev_rows.append(e)
        db.insert_evidence(ev_rows)

        assert_unchanged(before, path)
        elapsed = time.time() - t0
        route = summary.get("primary_route") or (segments[0].get("road") if segments else None)
        borough = ",".join(summary.get("boroughs") or [])
        geo_log(
            f"GEO asset={aid} DONE gps={len(gps)} ocr={len(detections)} "
            f"route={route} borough={borough} confidence={summary.get('confidence'):.2f} "
            f"status={geo_status} t={elapsed:.1f}s"
        )
        return {
            "ok": True,
            "asset_id": aid,
            "path": str(path),
            "duration": probe.get("duration_sec"),
            "geo_status": geo_status,
            "summary": summary,
            "route": route,
            "confidence": summary.get("confidence"),
            "processing_time_sec": round(elapsed, 2),
            "sidecar": str(sidecar),
            "gps_count": len(gps),
            "detection_count": len(detections),
            "segment_count": len(segments),
        }
    except SourceSafetyError as exc:
        geo_log(f"GEO asset={aid} FAIL_SAFE {exc}")
        return {"ok": False, "asset_id": aid, "error": str(exc), "fail_safe": True}
    except Exception as exc:
        geo_log(f"GEO asset={aid} FAILED {exc!r}")
        try:
            st = path.stat()
            db.upsert_asset(
                {
                    "asset_id": aid,
                    "source_path": str(path),
                    "file_name": path.name,
                    "file_size": int(st.st_size),
                    "mtime": float(st.st_mtime),
                    "scan_status": "FAILED",
                    "geo_status": "FAILED",
                    "last_scanned_at": _utc(),
                    "pipeline_version": pipeline_version,
                    "meta": {"error": repr(exc)},
                }
            )
        except Exception:
            pass
        try:
            assert_unchanged(before, path)
        except SourceSafetyError:
            pass
        return {"ok": False, "asset_id": aid, "error": repr(exc)}
