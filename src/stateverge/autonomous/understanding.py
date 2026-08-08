"""Heuristic NYC driving understanding — path/metadata first, always with confidence."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

# (pattern, label, base_confidence)
_LOC_PATTERNS: list[tuple[re.Pattern[str], str, float]] = [
    (re.compile(r"times[\s_-]?square|timessquare", re.I), "Times Square", 0.75),
    (re.compile(r"\bmidtown\b", re.I), "Midtown", 0.65),
    (re.compile(r"\bdumbo\b", re.I), "DUMBO", 0.7),
    (re.compile(r"williamsburg", re.I), "Williamsburg", 0.65),
    (re.compile(r"soho", re.I), "SoHo", 0.6),
    (re.compile(r"chinatown", re.I), "Chinatown", 0.6),
    (re.compile(r"financial[\s_-]?district|\bfidi\b", re.I), "Financial District", 0.6),
    (re.compile(r"(?<![a-z0-9])jfk(?![a-z0-9])", re.I), "JFK", 0.8),
    (re.compile(r"(?<![a-z0-9])lga(?![a-z0-9])|laguardia", re.I), "LGA", 0.8),
    (re.compile(r"(?<![a-z0-9])ewr(?![a-z0-9])|newark", re.I), "EWR", 0.75),
]

_ROAD_PATTERNS: list[tuple[re.Pattern[str], str, float]] = [
    (re.compile(r"(?<![a-z0-9])fdr(?![a-z0-9])", re.I), "FDR", 0.7),
    (re.compile(r"west[\s_-]?side[\s_-]?highway|(?<![a-z0-9])wsh(?![a-z0-9])", re.I), "West Side Highway", 0.65),
    (re.compile(r"(?<![a-z0-9])bqe(?![a-z0-9])", re.I), "BQE", 0.7),
    (re.compile(r"belt[\s_-]?parkway", re.I), "Belt Parkway", 0.65),
    (re.compile(r"van[\s_-]?wyck", re.I), "Van Wyck", 0.7),
    (re.compile(r"grand[\s_-]?central[\s_-]?parkway|\bgcp\b", re.I), "Grand Central Parkway", 0.65),
    (re.compile(r"(?<![a-z0-9])lie(?![a-z0-9])|long[\s_-]?island[\s_-]?expressway", re.I), "LIE", 0.65),
    (re.compile(r"brooklyn[\s_-]?bridge", re.I), "Brooklyn Bridge", 0.75),
    (re.compile(r"manhattan[\s_-]?bridge", re.I), "Manhattan Bridge", 0.75),
    (re.compile(r"williamsburg[\s_-]?bridge", re.I), "Williamsburg Bridge", 0.7),
    (re.compile(r"queensboro|59th[\s_-]?street[\s_-]?bridge", re.I), "Queensboro Bridge", 0.7),
    (re.compile(r"holland[\s_-]?tunnel", re.I), "Holland Tunnel", 0.75),
    (re.compile(r"lincoln[\s_-]?tunnel", re.I), "Lincoln Tunnel", 0.75),
    (re.compile(r"queens[\s_-]?midtown[\s_-]?tunnel", re.I), "Queens Midtown Tunnel", 0.7),
]

_BOROUGH: list[tuple[re.Pattern[str], str, float]] = [
    (re.compile(r"manhattan", re.I), "Manhattan", 0.55),
    (re.compile(r"brooklyn", re.I), "Brooklyn", 0.55),
    (re.compile(r"queens", re.I), "Queens", 0.55),
    (re.compile(r"\bbronx\b", re.I), "Bronx", 0.55),
    (re.compile(r"staten", re.I), "Staten Island", 0.55),
    (re.compile(r"\bnj\b|new[\s_-]?jersey", re.I), "New Jersey", 0.5),
]

_TIME: list[tuple[re.Pattern[str], str, float]] = [
    (re.compile(r"sunrise|dawn", re.I), "sunrise", 0.6),
    (re.compile(r"sunset|golden[\s_-]?hour", re.I), "golden_hour", 0.6),
    (re.compile(r"night|midnight|晚|夜", re.I), "night", 0.55),
    (re.compile(r"morning", re.I), "morning", 0.5),
    (re.compile(r"\bday\b|afternoon", re.I), "day", 0.4),
]

_WEATHER: list[tuple[re.Pattern[str], str, float]] = [
    (re.compile(r"rain|rainy|wet|storm", re.I), "rain", 0.55),
    (re.compile(r"snow|blizzard", re.I), "snow", 0.6),
    (re.compile(r"fog|mist", re.I), "fog", 0.55),
]


def _match_all(blob: str, patterns: list[tuple[re.Pattern[str], str, float]]) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    seen: set[str] = set()
    for rx, label, conf in patterns:
        if rx.search(blob) and label not in seen:
            seen.add(label)
            found.append({"label": label, "confidence": conf, "source": "path_metadata"})
    return found


def understand_asset(path: Path, probe_row: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return scene/route features. Never claims certainty without evidence."""
    blob = str(path)
    name = path.name
    locations = _match_all(blob, _LOC_PATTERNS)
    roads = _match_all(blob, _ROAD_PATTERNS)
    boroughs = _match_all(blob, _BOROUGH)
    time_of_day = _match_all(blob, _TIME)
    weather = _match_all(blob, _WEATHER)

    hints = (probe_row or {}).get("hints") or {}
    if hints.get("night") and not any(t["label"] == "night" for t in time_of_day):
        time_of_day.append({"label": "night", "confidence": 0.5, "source": "filename_hint"})
    if hints.get("rain") and not any(w["label"] == "rain" for w in weather):
        weather.append({"label": "rain", "confidence": 0.5, "source": "filename_hint"})
    if hints.get("ferry"):
        locations.append({"label": "Staten Island Ferry", "confidence": 0.7, "source": "filename_hint"})

    # Route sketch: ordered unique road/landmark labels if multiple
    route_nodes = [x["label"] for x in roads + locations]
    route_confidence = 0.0
    if len(route_nodes) >= 2:
        route_confidence = min(x["confidence"] for x in (roads + locations)[:3]) * 0.85
    elif len(route_nodes) == 1:
        route_confidence = (roads + locations)[0]["confidence"] * 0.5

    overall = 0.2
    if locations or roads or boroughs:
        overall = max(
            [x["confidence"] for x in locations + roads + boroughs] or [0.2]
        )

    return {
        "schema_version": "understanding_v1",
        "time_of_day": time_of_day,
        "weather": weather,
        "boroughs": boroughs,
        "locations": locations,
        "roads": roads,
        "route": {
            "nodes": route_nodes,
            "confidence": round(route_confidence, 3),
            "note": "path/metadata inference only; GPS/map-match not yet applied",
        },
        "overall_location_confidence": round(overall, 3),
        "low_confidence": overall < 0.55,
        "source_name": name,
    }
