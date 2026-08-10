"""Read-only video metadata + GPS extraction (ffprobe / exiftool)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from stateverge.autonomous.media_probe import probe as ffprobe_basic

ISO6709_RE = re.compile(
    r"([+-]\d+(?:\.\d+)?)([+-]\d+(?:\.\d+)?)(?:([+-]\d+(?:\.\d+)?))?/"
)


def _exiftool(path: Path) -> dict[str, Any]:
    exe = shutil.which("exiftool")
    if not exe:
        return {}
    try:
        r = subprocess.run(
            [exe, "-json", "-n", "-G1", str(path)],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        data = json.loads(r.stdout or "[]")
        return data[0] if data else {}
    except Exception:
        return {}


def _parse_iso6709(val: str) -> tuple[float, float, float | None] | None:
    m = ISO6709_RE.search(val or "")
    if not m:
        return None
    lat, lon = float(m.group(1)), float(m.group(2))
    alt = float(m.group(3)) if m.group(3) else None
    return lat, lon, alt


def extract_metadata(path: Path) -> dict[str, Any]:
    """READ-ONLY. Never writes to path."""
    basic = ffprobe_basic(path)
    exif = _exiftool(path)
    gps_points: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []

    # Apple QuickTime ISO6709
    for key in (
        "Keys:GPSCoordinates",
        "Composite:GPSPosition",
        "QuickTime:GPSCoordinates",
        "ItemList:GPSCoordinates",
    ):
        val = exif.get(key)
        if isinstance(val, str):
            parsed = _parse_iso6709(val)
            if parsed:
                lat, lon, alt = parsed
                gps_points.append(
                    {
                        "timestamp_sec": 0.0,
                        "latitude": lat,
                        "longitude": lon,
                        "altitude": alt,
                        "speed": None,
                        "heading": None,
                        "source": "iphone_metadata",
                        "confidence": 0.72,  # single-point weak for whole video
                    }
                )
                evidence.append(
                    {
                        "timestamp_sec": 0.0,
                        "evidence_type": "single_gps",
                        "value": f"{lat},{lon}",
                        "confidence": 0.72,
                        "source": "iphone_metadata",
                        "details": {"note": "single_point_not_full_track"},
                    }
                )
                break

    lat = exif.get("Composite:GPSLatitude") or exif.get("EXIF:GPSLatitude")
    lon = exif.get("Composite:GPSLongitude") or exif.get("EXIF:GPSLongitude")
    if lat is not None and lon is not None and not gps_points:
        try:
            gps_points.append(
                {
                    "timestamp_sec": 0.0,
                    "latitude": float(lat),
                    "longitude": float(lon),
                    "altitude": float(exif["Composite:GPSAltitude"]) if exif.get("Composite:GPSAltitude") is not None else None,
                    "speed": None,
                    "heading": None,
                    "source": "embedded_gps",
                    "confidence": 0.75,
                }
            )
            evidence.append(
                {
                    "timestamp_sec": 0.0,
                    "evidence_type": "single_gps",
                    "value": f"{lat},{lon}",
                    "confidence": 0.75,
                    "source": "embedded_gps",
                    "details": {"note": "single_point_not_full_track"},
                }
            )
        except (TypeError, ValueError):
            pass

    creation = (
        exif.get("QuickTime:CreateDate")
        or exif.get("Keys:CreationDate")
        or exif.get("EXIF:DateTimeOriginal")
        or basic.get("creation_time")
    )
    return {
        "probe": basic,
        "exif_keys": sorted(exif.keys())[:80],
        "creation_time": str(creation) if creation else None,
        "make": exif.get("EXIF:Make") or exif.get("QuickTime:Make"),
        "model": exif.get("EXIF:Model") or exif.get("QuickTime:Model"),
        "gps_points": gps_points,
        "evidence": evidence,
        "has_continuous_gps": False,  # continuous track extraction reserved
        "gps_point_count": len(gps_points),
    }
