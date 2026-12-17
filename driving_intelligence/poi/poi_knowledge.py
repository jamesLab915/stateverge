"""Sourced NYC POI catalog. Narration facts MUST include source_urls. No hallucinated history."""

from __future__ import annotations

from typing import Any

from driving_intelligence.schemas import PoiRecord

# Only facts with a public source URL. tourism_importance is editorial prior, not a trend number.
_POIS: list[dict[str, Any]] = [
    {
        "poi_id": "poi_brooklyn_bridge",
        "name": "Brooklyn Bridge",
        "alternate_names": ["Brooklyn Br", "纽约布鲁克林大桥"],
        "latitude": 40.7061,
        "longitude": -73.9969,
        "category": "bridge",
        "city": "New York City",
        "neighborhood": "DUMBO / Civic Center",
        "built_year": 1883,
        "architect": "John A. Roebling",
        "tourism_importance": 0.95,
        "visual_importance": 0.95,
        "best_view_direction": "westbound from Brooklyn / eastbound toward towers",
        "history_summary": "Opened May 24, 1883; spans the East River between Manhattan and Brooklyn.",
        "narration_facts": [
            {
                "text": "The Brooklyn Bridge opened on May 24, 1883.",
                "source_urls": ["https://en.wikipedia.org/wiki/Brooklyn_Bridge"],
            },
            {
                "text": "John A. Roebling designed the bridge; Washington Roebling supervised construction after John's death.",
                "source_urls": ["https://en.wikipedia.org/wiki/Brooklyn_Bridge"],
            },
        ],
        "source_urls": [
            "https://en.wikipedia.org/wiki/Brooklyn_Bridge",
            "https://www.wikidata.org/wiki/Q125806",
        ],
        "confidence": 0.9,
    },
    {
        "poi_id": "poi_manhattan_bridge",
        "name": "Manhattan Bridge",
        "alternate_names": ["Manhattan Br"],
        "latitude": 40.7074,
        "longitude": -73.9903,
        "category": "bridge",
        "city": "New York City",
        "neighborhood": "DUMBO / Chinatown",
        "built_year": 1909,
        "architect": None,
        "tourism_importance": 0.8,
        "visual_importance": 0.85,
        "best_view_direction": "westbound toward Manhattan",
        "history_summary": "Suspension bridge opened in 1909 connecting Canal Street, Manhattan, to Flatbush Avenue, Brooklyn.",
        "narration_facts": [
            {
                "text": "The Manhattan Bridge opened in 1909.",
                "source_urls": ["https://en.wikipedia.org/wiki/Manhattan_Bridge"],
            }
        ],
        "source_urls": ["https://en.wikipedia.org/wiki/Manhattan_Bridge", "https://www.wikidata.org/wiki/Q125010"],
        "confidence": 0.88,
    },
    {
        "poi_id": "poi_holland_tunnel",
        "name": "Holland Tunnel",
        "alternate_names": ["Holland Tun"],
        "latitude": 40.7275,
        "longitude": -74.0210,
        "category": "tunnel",
        "city": "New York City",
        "neighborhood": "Hudson Square / Jersey City",
        "built_year": 1927,
        "architect": None,
        "tourism_importance": 0.7,
        "visual_importance": 0.65,
        "best_view_direction": "portal approach",
        "history_summary": "Opened 1927; vehicular tunnel under the Hudson River between Manhattan and Jersey City.",
        "narration_facts": [
            {
                "text": "The Holland Tunnel opened in 1927, connecting Manhattan and Jersey City.",
                "source_urls": ["https://en.wikipedia.org/wiki/Holland_Tunnel"],
            }
        ],
        "source_urls": ["https://en.wikipedia.org/wiki/Holland_Tunnel", "https://www.wikidata.org/wiki/Q1141005"],
        "confidence": 0.88,
    },
    {
        "poi_id": "poi_times_square",
        "name": "Times Square",
        "alternate_names": ["Time Sq", "Times Sq"],
        "latitude": 40.7580,
        "longitude": -73.9855,
        "category": "landmark",
        "city": "New York City",
        "neighborhood": "Midtown",
        "built_year": None,
        "architect": None,
        "tourism_importance": 0.92,
        "visual_importance": 0.9,
        "best_view_direction": "along Broadway / 7th Avenue",
        "history_summary": "Formerly Longacre Square; renamed in 1904 after The New York Times moved nearby.",
        "narration_facts": [
            {
                "text": "Times Square was renamed in 1904 when The New York Times opened its building there.",
                "source_urls": ["https://en.wikipedia.org/wiki/Times_Square"],
            }
        ],
        "source_urls": ["https://en.wikipedia.org/wiki/Times_Square", "https://www.wikidata.org/wiki/Q11259"],
        "confidence": 0.9,
    },
    {
        "poi_id": "poi_soho",
        "name": "SoHo",
        "alternate_names": ["Soho"],
        "latitude": 40.7233,
        "longitude": -74.0030,
        "category": "neighborhood",
        "city": "New York City",
        "neighborhood": "SoHo",
        "built_year": None,
        "architect": None,
        "tourism_importance": 0.75,
        "visual_importance": 0.8,
        "best_view_direction": "cast-iron facades along Broadway / Greene",
        "history_summary": "SoHo is a Manhattan neighborhood known for 19th-century cast-iron architecture.",
        "narration_facts": [
            {
                "text": "SoHo's name is a contraction of 'South of Houston Street'.",
                "source_urls": ["https://en.wikipedia.org/wiki/SoHo,_Manhattan"],
            }
        ],
        "source_urls": ["https://en.wikipedia.org/wiki/SoHo,_Manhattan"],
        "confidence": 0.85,
    },
    {
        "poi_id": "poi_chinatown_ny",
        "name": "Chinatown",
        "alternate_names": ["Manhattan Chinatown"],
        "latitude": 40.7158,
        "longitude": -73.9970,
        "category": "neighborhood",
        "city": "New York City",
        "neighborhood": "Chinatown",
        "built_year": None,
        "architect": None,
        "tourism_importance": 0.8,
        "visual_importance": 0.78,
        "best_view_direction": "Canal / Mott / Bowery",
        "history_summary": "Manhattan Chinatown is one of the oldest Chinese ethnic enclaves in the Western Hemisphere.",
        "narration_facts": [
            {
                "text": "Manhattan's Chinatown grew around Mott, Pell, and Doyers Streets in the late 19th century.",
                "source_urls": ["https://en.wikipedia.org/wiki/Chinatown,_Manhattan"],
            }
        ],
        "source_urls": ["https://en.wikipedia.org/wiki/Chinatown,_Manhattan"],
        "confidence": 0.85,
    },
    {
        "poi_id": "poi_fdr_drive",
        "name": "FDR Drive",
        "alternate_names": ["FDR", "Franklin D. Roosevelt East River Drive"],
        "latitude": 40.738,
        "longitude": -73.973,
        "category": "highway",
        "city": "New York City",
        "neighborhood": "East Side",
        "built_year": None,
        "architect": None,
        "tourism_importance": 0.55,
        "visual_importance": 0.7,
        "best_view_direction": "southbound skyline / East River",
        "history_summary": "Limited-access parkway along Manhattan's east waterfront.",
        "narration_facts": [
            {
                "text": "FDR Drive is a parkway along the East River on Manhattan's east side.",
                "source_urls": ["https://en.wikipedia.org/wiki/FDR_Drive"],
            }
        ],
        "source_urls": ["https://en.wikipedia.org/wiki/FDR_Drive"],
        "confidence": 0.85,
    },
]


def catalog() -> list[dict[str, Any]]:
    out = []
    for raw in _POIS:
        rec = PoiRecord(
            poi_id=raw["poi_id"],
            name=raw["name"],
            alternate_names=list(raw.get("alternate_names") or []),
            latitude=raw.get("latitude"),
            longitude=raw.get("longitude"),
            category=raw.get("category"),
            city=raw.get("city"),
            neighborhood=raw.get("neighborhood"),
            history_summary=raw.get("history_summary"),
            built_year=raw.get("built_year"),
            architect=raw.get("architect"),
            tourism_importance=raw.get("tourism_importance"),
            visual_importance=raw.get("visual_importance"),
            best_view_direction=raw.get("best_view_direction"),
            narration_facts=list(raw.get("narration_facts") or []),
            source_urls=list(raw.get("source_urls") or []),
            confidence=float(raw.get("confidence") or 0.8),
            evidence={"kind": "REAL_SIGNAL", "sources": list(raw.get("source_urls") or [])},
        ).to_dict()
        out.append(rec)
    return out
