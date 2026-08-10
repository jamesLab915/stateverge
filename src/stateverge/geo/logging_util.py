"""Geo structured log → data/geo/logs/geo.log"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from stateverge.geo.paths import ensure_geo_dirs


def geo_log(msg: str) -> None:
    g = ensure_geo_dirs()
    path = g / "logs" / "geo.log"
    line = f"{datetime.now(timezone.utc).isoformat()} {msg}\n"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line)
