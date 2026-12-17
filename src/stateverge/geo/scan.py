"""Scan / backfill orchestration — resume, idempotent, commit-per-asset."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from stateverge.autonomous.config import load_config, repo_root, resolve_path
from stateverge.autonomous.db import AutonomousDB
from stateverge.geo.db import GeoDB
from stateverge.geo.pipeline import process_asset
from stateverge.geo.paths import ensure_geo_dirs

try:
    from utils.storage_roots import identity_path, raw_inbox_dirs, resolve_media_path
except Exception:  # pragma: no cover
    def resolve_media_path(path):  # type: ignore
        return Path(path)

    def identity_path(path):  # type: ignore
        return Path(path)

    def raw_inbox_dirs():  # type: ignore
        return []


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _ffmpeg_busy() -> bool:
    """Heuristic: pause backfill if heavy ffmpeg render is running."""
    try:
        import subprocess

        r = subprocess.run(["pgrep", "-fl", "ffmpeg"], capture_output=True, text=True)
        text = r.stdout or ""
        # ignore our own short frame extracts when possible — look for long encodes
        return "h264_videotoolbox" in text or "libx264" in text and "_preview" not in text
    except Exception:
        return False


def iter_candidate_paths(*, limit: int | None = None) -> list[Path]:
    """Prefer autonomous asset registry; fallback to configured inbox dirs."""
    ensure_geo_dirs()
    paths: list[Path] = []
    seen: set[str] = set()
    # 1) autonomous DB
    try:
        acfg = load_config()
        adb = AutonomousDB(resolve_path(acfg.get("db_path") or "data/autonomous/stateverge_autonomous.db"))
        with adb.connect() as conn:
            rows = conn.execute("SELECT path FROM assets ORDER BY updated_at DESC").fetchall()
        for r in rows:
            p = resolve_media_path(Path(str(r["path"])))
            key = str(identity_path(p))
            if key in seen:
                continue
            if p.is_file() and p.suffix.lower() in (".mp4", ".mov", ".m4v"):
                seen.add(key)
                paths.append(p)
                if limit and len(paths) >= limit:
                    return paths
    except Exception:
        pass
    # 2) inbox dirs from autonomous config
    try:
        acfg = load_config()
        for d in list(acfg.get("inbox_dirs") or [str(x) for x in raw_inbox_dirs()]):
            root = Path(d)
            if not root.is_dir():
                continue
            for p in root.rglob("*"):
                if not p.is_file():
                    continue
                if p.name.startswith(".") or p.suffix.lower() not in (".mp4", ".mov", ".m4v"):
                    continue
                key = str(p.resolve())
                if key in seen:
                    continue
                seen.add(key)
                paths.append(p.resolve())
                if limit and len(paths) >= limit:
                    return paths
    except Exception:
        pass
    return paths


def run_scan(
    *,
    all_assets: bool = False,
    asset_id: str | None = None,
    path: Path | None = None,
    resume: bool = True,
    limit: int | None = 10,
    force: bool = False,
    dry_run: bool = False,
    enable_ocr: bool = True,
    sample: bool = True,
    respect_render_load: bool = True,
) -> dict[str, Any]:
    cfg_path = repo_root() / "config" / "geo" / "geo_v1.json"
    gcfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
    db = GeoDB(repo_root() / str(gcfg.get("db_path") or "data/geo/db/geo_index.sqlite"))
    run_id = f"geo_{uuid.uuid4().hex[:10]}"
    started = _utc()
    processed = skipped = failed = unknown = 0
    results: list[dict[str, Any]] = []

    candidates: list[Path] = []
    if path:
        candidates = [path.expanduser().resolve()]
    elif asset_id:
        # find in autonomous or geo db
        row = db.get_asset(asset_id)
        if row:
            candidates = [resolve_media_path(Path(row["source_path"]))]
        else:
            try:
                acfg = load_config()
                adb = AutonomousDB(resolve_path(acfg.get("db_path") or "data/autonomous/stateverge_autonomous.db"))
                a = adb.get(asset_id)
                if a:
                    candidates = [resolve_media_path(Path(a["path"]))]
            except Exception:
                pass
    else:
        lim = None if all_assets else (limit or 10)
        candidates = iter_candidate_paths(limit=lim)

    db.record_run(
        {
            "run_id": run_id,
            "started_at": started,
            "asset_count": len(candidates),
            "processed": 0,
            "skipped": 0,
            "failed": 0,
            "unknown": 0,
            "version": gcfg.get("pipeline_version"),
        }
    )

    for p in candidates:
        sample_i, enable_ocr_i = sample, enable_ocr
        if respect_render_load and (gcfg.get("pause_when_ffmpeg_render", True)) and _ffmpeg_busy():
            # soft pause for THIS item only — re-checked fresh every iteration, so
            # processing resumes at full quality as soon as the render finishes.
            if os.environ.get("SV_GEO_IGNORE_RENDER_LOAD") != "1":
                sample_i = False  # degrade: metadata/path only
                enable_ocr_i = False

        force_i = force or (not resume)
        out = process_asset(
            p,
            db=db,
            force=force_i if force else False,
            dry_run=dry_run,
            enable_ocr=enable_ocr_i,
            sample=sample_i,
        )
        # resume: process_asset already skips when appropriate when force=False
        if out.get("skipped"):
            skipped += 1
        elif out.get("ok"):
            processed += 1
            if (out.get("geo_status") or "") == "UNKNOWN":
                unknown += 1
        else:
            failed += 1
        results.append(out)
        db.record_run(
            {
                "run_id": run_id,
                "started_at": started,
                "finished_at": _utc(),
                "asset_count": len(candidates),
                "processed": processed,
                "skipped": skipped,
                "failed": failed,
                "unknown": unknown,
                "version": gcfg.get("pipeline_version"),
            }
        )

    return {
        "run_id": run_id,
        "started_at": started,
        "finished_at": _utc(),
        "asset_count": len(candidates),
        "processed": processed,
        "skipped": skipped,
        "failed": failed,
        "unknown": unknown,
        "results": results,
        "counts": db.counts(),
    }


def health() -> dict[str, Any]:
    from stateverge.geo.map_manager import MapManager

    ensure_geo_dirs()
    cfg_path = repo_root() / "config" / "geo" / "geo_v1.json"
    gcfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
    db = GeoDB(repo_root() / str(gcfg.get("db_path") or "data/geo/db/geo_index.sqlite"))
    mm = MapManager(gcfg, db=db)
    regions = mm.list_regions()
    return {
        "ok": True,
        "geo_version": gcfg.get("version"),
        "pipeline_version": gcfg.get("pipeline_version"),
        "db": str(db.path),
        "counts": db.counts(),
        "regions": {k: {"installed": v.get("installed"), "size_bytes": v.get("size_bytes")} for k, v in regions.items()},
        "ffmpeg_busy": _ffmpeg_busy(),
    }
