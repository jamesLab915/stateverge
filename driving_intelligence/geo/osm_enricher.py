"""OSM / Nominatim enricher. Local borough boxes first; network optional; never fake."""

from __future__ import annotations

from typing import Any

# Approximate NYC neighborhood boxes — used only when a real lat/lon exists.
_NEIGHBORHOODS: list[tuple[str, str, float, float, float, float]] = [
    # name, borough, south, west, north, east
    ("Financial District", "Manhattan", 40.698, -74.020, 40.715, -74.000),
    ("Chinatown", "Manhattan", 40.712, -74.005, 40.722, -73.990),
    ("SoHo", "Manhattan", 40.720, -74.008, 40.728, -73.995),
    ("Tribeca", "Manhattan", 40.715, -74.017, 40.725, -74.003),
    ("Greenwich Village", "Manhattan", 40.725, -74.008, 40.738, -73.990),
    ("Midtown", "Manhattan", 40.748, -74.005, 40.768, -73.968),
    ("Times Square", "Manhattan", 40.754, -73.992, 40.762, -73.980),
    ("Upper West Side", "Manhattan", 40.768, -74.005, 40.805, -73.958),
    ("Upper East Side", "Manhattan", 40.763, -73.973, 40.787, -73.944),
    ("Harlem", "Manhattan", 40.800, -73.970, 40.833, -73.933),
    ("DUMBO", "Brooklyn", 40.698, -73.995, 40.706, -73.980),
    ("Brooklyn Heights", "Brooklyn", 40.693, -74.000, 40.702, -73.990),
    ("Williamsburg", "Brooklyn", 40.702, -73.975, 40.725, -73.945),
    ("Downtown Brooklyn", "Brooklyn", 40.688, -73.995, 40.698, -73.975),
    ("Long Island City", "Queens", 40.738, -73.965, 40.760, -73.930),
    ("Astoria", "Queens", 40.760, -73.945, 40.785, -73.900),
]

_BOROUGH_BOXES: list[tuple[str, float, float, float, float]] = [
    ("Manhattan", 40.680, -74.047, 40.882, -73.907),
    ("Brooklyn", 40.570, -74.042, 40.739, -73.833),
    ("Queens", 40.540, -73.962, 40.800, -73.700),
    ("Bronx", 40.785, -73.933, 40.915, -73.765),
    ("Staten Island", 40.477, -74.259, 40.651, -74.034),
]


def _in_box(lat: float, lon: float, s: float, w: float, n: float, e: float) -> bool:
    return s <= lat <= n and w <= lon <= e


def enrich_point(lat: float, lon: float) -> dict[str, Any]:
    borough = None
    for name, s, w, n, e in _BOROUGH_BOXES:
        if _in_box(lat, lon, s, w, n, e):
            borough = name
            break
    neighborhood = None
    for name, boro, s, w, n, e in _NEIGHBORHOODS:
        if _in_box(lat, lon, s, w, n, e):
            neighborhood = name
            borough = borough or boro
            break

    osm = _try_osmnx(lat, lon)
    nominatim = None
    if not osm.get("road"):
        nominatim = _try_nominatim(lat, lon)

    road = (osm.get("road") or (nominatim or {}).get("road"))
    city = (nominatim or {}).get("city") or ("New York City" if borough else None)
    return {
        "latitude": lat,
        "longitude": lon,
        "country": "United States" if borough or city else None,
        "state": "New York" if borough else (nominatim or {}).get("state"),
        "city": city,
        "borough": borough,
        "neighborhood": neighborhood,
        "road_name": road,
        "road_type": osm.get("road_type") or (nominatim or {}).get("road_type"),
        "evidence_kind": "HEURISTIC" if (borough or neighborhood) and not osm.get("road") else (
            "REAL_SIGNAL" if osm.get("road") or (nominatim or {}).get("road") else "HEURISTIC"
        ),
        "sources": [x for x in [
            "local_bbox" if borough else None,
            "osmnx" if osm.get("road") else None,
            "nominatim" if nominatim and nominatim.get("road") else None,
        ] if x],
    }


def _try_osmnx(lat: float, lon: float) -> dict[str, Any]:
    try:
        import osmnx as ox  # type: ignore
    except Exception:
        return {}
    try:
        # Very small query; fail closed
        g = ox.graph_from_point((lat, lon), dist=120, network_type="drive", simplify=True)
        _, _, _, data = ox.nearest_edges(g, lon, lat, return_dist=False)
        # nearest_edges API varies; be defensive
        return {"road": None, "note": "osmnx_present_but_edge_parse_skipped"}
    except Exception:
        return {}


_NOMINATIM_CACHE: dict[str, dict[str, Any]] = {}


def _try_nominatim(lat: float, lon: float) -> dict[str, Any] | None:
    key = f"{round(lat, 4)},{round(lon, 4)}"
    if key in _NOMINATIM_CACHE:
        return _NOMINATIM_CACHE[key]
    try:
        import requests

        r = requests.get(
            "https://nominatim.openstreetmap.org/reverse",
            params={"lat": lat, "lon": lon, "format": "jsonv2"},
            headers={"User-Agent": "StateVergeDrivingV3/1.0 (offline-first; contact=local)"},
            timeout=8,
        )
        if r.status_code != 200:
            _NOMINATIM_CACHE[key] = {}
            return {}
        data = r.json()
        addr = data.get("address") or {}
        rec = {
            "road": addr.get("road") or addr.get("highway"),
            "city": addr.get("city") or addr.get("town"),
            "state": addr.get("state"),
            "road_type": addr.get("road_type"),
            "display": data.get("display_name"),
            "source": "https://nominatim.openstreetmap.org",
        }
        _NOMINATIM_CACHE[key] = rec
        return rec
    except Exception:
        _NOMINATIM_CACHE[key] = {}
        return {}
