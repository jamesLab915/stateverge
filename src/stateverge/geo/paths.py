"""Geo path roots — derived data only; never under source media trees."""

from __future__ import annotations

from pathlib import Path

from stateverge.autonomous.config import repo_root


def geo_root(root: Path | None = None) -> Path:
    r = root or repo_root()
    return r / "data" / "geo"


def ensure_geo_dirs(root: Path | None = None) -> Path:
    g = geo_root(root)
    for rel in (
        "maps/osm",
        "maps/processed",
        "maps/cache",
        "db",
        "assets",
        "tracks",
        "frames",
        "detections",
        "routes",
        "sidecars",
        "reports",
        "logs",
        "quarantine",
    ):
        (g / rel).mkdir(parents=True, exist_ok=True)
    return g
