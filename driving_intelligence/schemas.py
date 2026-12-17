"""Canonical V3 records. Empty shells are forbidden — unused fields are explicit UNKNOWNs with evidence."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from typing import Any

UNKNOWN = "UNKNOWN"
NO_GPS = "NO_GPS"
NOT_AVAILABLE = "NOT_AVAILABLE"


def _f(x: Any, default: float | None = None) -> float | None:
    if x is None or x == "" or x == UNKNOWN:
        return default
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


@dataclass
class Evidence:
    sources: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    kind: str = "UNKNOWN"  # REAL_SIGNAL | HEURISTIC | UNKNOWN | NOT_AVAILABLE

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DrivingScene:
    scene_id: str
    video_id: str
    source_path: str
    start_time: float
    end_time: float
    duration: float
    frame_start: int | None = None
    frame_end: int | None = None
    latitude: float | None = None
    longitude: float | None = None
    heading: float | None = None
    speed: float | None = None
    country: str | None = None
    state: str | None = None
    city: str | None = None
    borough: str | None = None
    neighborhood: str | None = None
    road_name: str | None = None
    road_type: str | None = None
    road_class: str | None = None
    direction: str | None = None
    route_id: str | None = None
    route_position: float | None = None
    route_progress: float | None = None
    day_night: str | None = None
    weather: str | None = None
    rain: bool | None = None
    snow: bool | None = None
    fog: bool | None = None
    sunset: bool | None = None
    lighting: str | None = None
    traffic_density: str | None = None
    pedestrian_density: str | None = None
    camera_motion: str | None = None
    vehicle_motion: str | None = None
    visual_quality: float | None = None
    sharpness: float | None = None
    exposure: float | None = None
    stability: float | None = None
    bridge: str | None = None
    tunnel: str | None = None
    highway: bool | None = None
    city_street: bool | None = None
    intersection: bool | None = None
    landmarks: list[str] = field(default_factory=list)
    poi_ids: list[str] = field(default_factory=list)
    ocr_text: list[str] = field(default_factory=list)
    road_signs: list[str] = field(default_factory=list)
    scene_description: str | None = None
    tourism_value: float | None = None
    route_value: float | None = None
    visual_value: float | None = None
    narration_value: float | None = None
    editing_value: float | None = None
    novelty_score: float | None = None
    interestingness_score: float | None = None
    embedding_id: str | None = None
    confidence: float = 0.0
    evidence: dict[str, Any] = field(default_factory=dict)
    gps_status: str = NO_GPS

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["schema"] = "DRIVING_SCENE_v3"
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "DrivingScene":
        allowed = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in allowed})


@dataclass
class RouteSegment:
    route_id: str
    segment_id: str
    start_time: float
    end_time: float
    from_location: str = UNKNOWN
    to_location: str = UNKNOWN
    road_name: str | None = None
    direction: str | None = None
    distance: float | None = None
    duration: float = 0.0
    poi_passed: list[str] = field(default_factory=list)
    visual_summary: str | None = None
    confidence: float = 0.0
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["schema"] = "ROUTE_SEGMENT_v3"
        return d


@dataclass
class RouteTimeline:
    route_id: str
    video_id: str | None
    source_path: str | None
    segments: list[dict[str, Any]] = field(default_factory=list)
    unknown_pct: float | None = None
    known_pct: float | None = None
    gps_status: str = NO_GPS
    confidence: float = 0.0
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["schema"] = "ROUTE_TIMELINE_v3"
        return d


@dataclass
class PoiRecord:
    poi_id: str
    name: str
    alternate_names: list[str] = field(default_factory=list)
    latitude: float | None = None
    longitude: float | None = None
    category: str | None = None
    city: str | None = None
    neighborhood: str | None = None
    history_summary: str | None = None
    built_year: int | None = None
    architect: str | None = None
    tourism_importance: float | None = None
    visual_importance: float | None = None
    best_view_direction: str | None = None
    narration_facts: list[dict[str, Any]] = field(default_factory=list)
    source_urls: list[str] = field(default_factory=list)
    confidence: float = 0.0
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["schema"] = "POI_RECORD_v3"
        return d


@dataclass
class RouteOpportunity:
    route_candidate_id: str
    route_name: str
    city: str | None = None
    start_location: str | None = None
    end_location: str | None = None
    waypoints: list[str] = field(default_factory=list)
    youtube_demand: dict[str, Any] | None = None
    search_demand: dict[str, Any] | None = None
    tourism_value: float | None = None
    visual_value: float | None = None
    seasonality: dict[str, Any] | None = None
    channel_fit: float | None = None
    historic_performance: dict[str, Any] | None = None
    footage_availability: float | None = None
    footage_quality: float | None = None
    novelty: float | None = None
    estimated_final_duration: float | None = None
    route_score: float | None = None
    why_now: str | None = None
    evidence: dict[str, Any] = field(default_factory=dict)
    recommendation: str = "WATCH"  # MAKE | WATCH | SKIP

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["schema"] = "ROUTE_OPPORTUNITY_v3"
        return d


def empty_geo_fields() -> dict[str, Any]:
    """Honest unknowns — never fabricated coordinates."""
    return {
        "latitude": None,
        "longitude": None,
        "heading": None,
        "speed": None,
        "country": None,
        "state": None,
        "city": None,
        "borough": None,
        "neighborhood": None,
        "road_name": None,
        "gps_status": NO_GPS,
        "confidence": 0.0,
        "evidence": {"kind": "UNKNOWN", "notes": ["no_gps_no_ocr_match"], "sources": []},
    }


def clamp01(x: float | None) -> float | None:
    if x is None:
        return None
    return max(0.0, min(1.0, float(x)))


def score_100(x: float | None) -> float | None:
    if x is None:
        return None
    return max(0.0, min(100.0, float(x)))
