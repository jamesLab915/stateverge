"""Parse GPX / DJI SRT / sidecar GPS. Returns NO_GPS without fabricating tracks."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from driving_intelligence.schemas import NO_GPS

LAT_RE = re.compile(r"latitude[:\s]+([+-]?\d+\.\d+)", re.I)
LON_RE = re.compile(r"longitude[:\s]+([+-]?\d+\.\d+)", re.I)
# DJI SRT: [latitude: 40.70] [longitude: -73.99]
DJI_LAT = re.compile(r"\[latitude:\s*([+-]?\d+\.\d+)\]", re.I)
DJI_LON = re.compile(r"\[longitude:\s*([+-]?\d+\.\d+)\]", re.I)
TIME_RE = re.compile(
    r"(\d{2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{1,3})"
)


def _t(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms.ljust(3, "0")[:3]) / 1000.0


def parse_gpx(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        tree = ET.parse(path)
    except Exception:
        return []
    pts: list[dict[str, Any]] = []
    t0 = None
    for el in tree.iter():
        if not el.tag.lower().endswith("trkpt"):
            continue
        try:
            lat = float(el.attrib["lat"])
            lon = float(el.attrib["lon"])
        except (KeyError, ValueError):
            continue
        ts = None
        for child in el:
            if child.tag.lower().endswith("time") and child.text:
                ts = child.text
        pts.append({"latitude": lat, "longitude": lon, "time_iso": ts, "source": "gpx"})
    if not pts:
        return []
    # map to elapsed seconds if times exist
    from datetime import datetime

    out = []
    base = None
    for i, p in enumerate(pts):
        sec = float(i)
        if p.get("time_iso"):
            try:
                dt = datetime.fromisoformat(str(p["time_iso"]).replace("Z", "+00:00"))
                if base is None:
                    base = dt
                sec = (dt - base).total_seconds()
            except Exception:
                pass
        out.append({
            "timestamp_sec": round(sec, 3),
            "latitude": p["latitude"],
            "longitude": p["longitude"],
            "heading": None,
            "speed": None,
            "source": "gpx",
            "confidence": 0.9,
        })
    return out


def parse_dji_srt(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return []
    blocks = re.split(r"\n\s*\n", text)
    pts: list[dict[str, Any]] = []
    for block in blocks:
        lat_m = DJI_LAT.search(block) or LAT_RE.search(block)
        lon_m = DJI_LON.search(block) or LON_RE.search(block)
        if not lat_m or not lon_m:
            continue
        tm = TIME_RE.search(block)
        ts = _t(*tm.groups()[:4]) if tm else float(len(pts))
        try:
            lat, lon = float(lat_m.group(1)), float(lon_m.group(1))
        except ValueError:
            continue
        if abs(lat) < 1e-5 and abs(lon) < 1e-5:
            continue
        pts.append({
            "timestamp_sec": round(ts, 3),
            "latitude": lat,
            "longitude": lon,
            "heading": None,
            "speed": None,
            "source": "dji_srt",
            "confidence": 0.88,
        })
    return pts


def sidecar_candidates(video: Path) -> list[Path]:
    stem = video.with_suffix("")
    names = [
        video.with_suffix(".srt"),
        video.with_suffix(".SRT"),
        video.with_suffix(".gpx"),
        video.with_suffix(".GPX"),
        Path(str(stem) + ".srt"),
        Path(str(stem) + "_01.srt"),
        video.parent / f"{video.stem}.gpx",
    ]
    return [p for p in names if p.is_file()]


def extract_points(video: Path) -> dict[str, Any]:
    """Combine existing geo metadata + GPX + SRT. Never invent coordinates."""
    points: list[dict[str, Any]] = []
    sources: list[str] = []
    try:
        from stateverge.geo.metadata import extract_metadata

        meta = extract_metadata(video)
        gps = list(meta.get("gps_points") or [])
        if gps:
            points.extend(gps)
            sources.append("embedded_metadata")
        meta_probe = meta
    except Exception as exc:
        meta_probe = {"error": repr(exc)}

    for side in sidecar_candidates(video):
        if side.suffix.lower() == ".gpx":
            g = parse_gpx(side)
            if g:
                points.extend(g)
                sources.append(f"gpx:{side.name}")
        elif side.suffix.lower() == ".srt":
            s = parse_dji_srt(side)
            if s:
                points.extend(s)
                sources.append(f"srt:{side.name}")

    if not points:
        return {
            "status": NO_GPS,
            "points": [],
            "n": 0,
            "sources": sources,
            "meta": {"probe_ok": bool(meta_probe)},
        }
    return {
        "status": "GPS_OK" if len(points) >= 2 else "GPS_SINGLE",
        "points": points,
        "n": len(points),
        "sources": sources,
        "meta": {"probe_ok": True},
    }


def point_at(points: list[dict[str, Any]], t: float) -> dict[str, Any] | None:
    if not points:
        return None
    best = min(points, key=lambda p: abs(float(p.get("timestamp_sec") or 0) - t))
    if abs(float(best.get("timestamp_sec") or 0) - t) > 45:
        # still return nearest for continuous tracks; caller checks
        return best
    return best
