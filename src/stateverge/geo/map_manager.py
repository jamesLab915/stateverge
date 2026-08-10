"""Offline OSM .osm.pbf region manager — download only on explicit update."""

from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import load_config, repo_root
from stateverge.geo.db import GeoDB
from stateverge.geo.paths import ensure_geo_dirs


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_geo_cfg() -> dict[str, Any]:
    p = repo_root() / "config" / "geo" / "geo_v1.json"
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))
    return {}


def _sha256_file(path: Path, *, chunk: int = 1024 * 1024) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


class MapManager:
    def __init__(self, geo_cfg: dict[str, Any] | None = None, db: GeoDB | None = None):
        self.cfg = geo_cfg or _load_geo_cfg()
        self.root = ensure_geo_dirs()
        self.osm_dir = self.root / "maps" / "osm"
        db_path = repo_root() / str(self.cfg.get("db_path") or "data/geo/db/geo_index.sqlite")
        self.db = db or GeoDB(db_path)
        self.manifest_path = self.osm_dir / "manifest.json"

    def list_regions(self) -> dict[str, Any]:
        regions = self.cfg.get("regions") or {}
        out = {}
        for name, meta in regions.items():
            local = self.osm_dir / f"{name}-latest.osm.pbf"
            out[name] = {
                **meta,
                "installed": local.is_file(),
                "path": str(local) if local.is_file() else None,
                "size_bytes": local.stat().st_size if local.is_file() else None,
            }
        return out

    def verify_region(self, region: str) -> dict[str, Any]:
        local = self.osm_dir / f"{region}-latest.osm.pbf"
        if not local.is_file():
            return {"region": region, "ok": False, "error": "not_installed"}
        size = local.stat().st_size
        if size < 1_000_000:
            return {"region": region, "ok": False, "error": "file_too_small", "size_bytes": size}
        sha = _sha256_file(local)
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO map_regions(region, url, local_path, size_bytes, sha256, downloaded_at, osm_timestamp, verified)
                VALUES(?,?,?,?,?,?,?,1)
                ON CONFLICT(region) DO UPDATE SET
                  size_bytes=excluded.size_bytes, sha256=excluded.sha256, verified=1
                """,
                (
                    region,
                    (self.cfg.get("regions") or {}).get(region, {}).get("url"),
                    str(local),
                    size,
                    sha,
                    _utc(),
                    None,
                ),
            )
            conn.commit()
        return {"region": region, "ok": True, "size_bytes": size, "sha256": sha}

    def ensure_region(self, region: str, *, download: bool = False) -> dict[str, Any]:
        """If installed, verify. Download only when download=True or update_region."""
        local = self.osm_dir / f"{region}-latest.osm.pbf"
        if local.is_file():
            return self.verify_region(region)
        if not download:
            return {"region": region, "ok": False, "error": "not_installed", "hint": "run map update"}
        return self.update_region(region)

    def update_region(self, region: str) -> dict[str, Any]:
        regions = self.cfg.get("regions") or {}
        if region not in regions:
            return {"region": region, "ok": False, "error": "unknown_region"}
        url = regions[region]["url"]
        local = self.osm_dir / f"{region}-latest.osm.pbf"
        tmp = local.with_suffix(".osm.pbf.partial")
        self.osm_dir.mkdir(parents=True, exist_ok=True)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "StateVergeGeo/1.0"})
            with urllib.request.urlopen(req, timeout=600) as resp, tmp.open("wb") as fh:
                while True:
                    chunk = resp.read(1024 * 1024)
                    if not chunk:
                        break
                    fh.write(chunk)
            tmp.replace(local)
        except Exception as exc:
            if tmp.is_file():
                tmp.unlink(missing_ok=True)
            return {"region": region, "ok": False, "error": repr(exc), "url": url}
        result = self.verify_region(region)
        result["downloaded"] = True
        result["url"] = url
        result["downloaded_at"] = _utc()
        # manifest
        man = {}
        if self.manifest_path.is_file():
            try:
                man = json.loads(self.manifest_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                man = {}
        man[region] = result
        self.manifest_path.write_text(json.dumps(man, indent=2) + "\n", encoding="utf-8")
        return result
