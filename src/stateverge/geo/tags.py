"""Canonical geo tag dictionary — avoid synonym spam."""

from __future__ import annotations

import re
from typing import Any

CANONICAL: dict[str, dict[str, str]] = {
    # key lower → {tag, tag_type}
    "nyc": {"tag": "New York City", "tag_type": "city"},
    "new york city": {"tag": "New York City", "tag_type": "city"},
    "new york, ny": {"tag": "New York City", "tag_type": "city"},
    "new york": {"tag": "New York", "tag_type": "state"},
    "ny": {"tag": "New York", "tag_type": "state"},
    "nj": {"tag": "New Jersey", "tag_type": "state"},
    "new jersey": {"tag": "New Jersey", "tag_type": "state"},
    "connecticut": {"tag": "Connecticut", "tag_type": "state"},
    "pennsylvania": {"tag": "Pennsylvania", "tag_type": "state"},
    "manhattan": {"tag": "Manhattan", "tag_type": "borough"},
    "brooklyn": {"tag": "Brooklyn", "tag_type": "borough"},
    "queens": {"tag": "Queens", "tag_type": "borough"},
    "bronx": {"tag": "Bronx", "tag_type": "borough"},
    "staten island": {"tag": "Staten Island", "tag_type": "borough"},
    "bqe": {"tag": "I-278", "tag_type": "highway"},
    "i-278": {"tag": "I-278", "tag_type": "highway"},
    "i278": {"tag": "I-278", "tag_type": "highway"},
    "fdr": {"tag": "FDR Drive", "tag_type": "highway"},
    "fdr drive": {"tag": "FDR Drive", "tag_type": "highway"},
    "west side highway": {"tag": "West Side Highway", "tag_type": "highway"},
    "lie": {"tag": "I-495", "tag_type": "highway"},
    "i-495": {"tag": "I-495", "tag_type": "highway"},
    "van wyck": {"tag": "I-678", "tag_type": "highway"},
    "i-678": {"tag": "I-678", "tag_type": "highway"},
    "cross bronx expressway": {"tag": "Cross Bronx Expressway", "tag_type": "highway"},
    "major deegan expressway": {"tag": "Major Deegan Expressway", "tag_type": "highway"},
    "major deegan": {"tag": "Major Deegan Expressway", "tag_type": "highway"},
    "bruckner expressway": {"tag": "Bruckner Expressway", "tag_type": "highway"},
    "belt parkway": {"tag": "Belt Parkway", "tag_type": "highway"},
    "grand central parkway": {"tag": "Grand Central Parkway", "tag_type": "highway"},
    "jackie robinson parkway": {"tag": "Jackie Robinson Parkway", "tag_type": "highway"},
    "interboro parkway": {"tag": "Jackie Robinson Parkway", "tag_type": "highway"},
    "henry hudson parkway": {"tag": "Henry Hudson Parkway", "tag_type": "highway"},
    "sprain brook parkway": {"tag": "Sprain Brook Parkway", "tag_type": "highway"},
    "hutchinson river parkway": {"tag": "Hutchinson River Parkway", "tag_type": "highway"},
    "prospect expressway": {"tag": "Prospect Expressway", "tag_type": "highway"},
    "staten island expressway": {"tag": "Staten Island Expressway", "tag_type": "highway"},
    "gowanus expressway": {"tag": "Gowanus Expressway", "tag_type": "highway"},
    "nassau expressway": {"tag": "Nassau Expressway", "tag_type": "highway"},
    "garden state parkway": {"tag": "Garden State Parkway", "tag_type": "highway"},
    "new jersey turnpike": {"tag": "New Jersey Turnpike", "tag_type": "highway"},
    "nj turnpike": {"tag": "New Jersey Turnpike", "tag_type": "highway"},
    "palisades interstate parkway": {"tag": "Palisades Interstate Parkway", "tag_type": "highway"},
    "cross island parkway": {"tag": "Cross Island Parkway", "tag_type": "highway"},
    "clearview expressway": {"tag": "Clearview Expressway", "tag_type": "highway"},
    "whitestone expressway": {"tag": "Whitestone Expressway", "tag_type": "highway"},
    "brooklyn bridge": {"tag": "Brooklyn Bridge", "tag_type": "bridge"},
    "manhattan bridge": {"tag": "Manhattan Bridge", "tag_type": "bridge"},
    "williamsburg bridge": {"tag": "Williamsburg Bridge", "tag_type": "bridge"},
    "queensboro bridge": {"tag": "Queensboro Bridge", "tag_type": "bridge"},
    "george washington bridge": {"tag": "George Washington Bridge", "tag_type": "bridge"},
    "verrazzano": {"tag": "Verrazzano-Narrows Bridge", "tag_type": "bridge"},
    "verrazzano-narrows bridge": {"tag": "Verrazzano-Narrows Bridge", "tag_type": "bridge"},
    "throgs neck bridge": {"tag": "Throgs Neck Bridge", "tag_type": "bridge"},
    "throgs neck": {"tag": "Throgs Neck Bridge", "tag_type": "bridge"},
    "bronx-whitestone bridge": {"tag": "Bronx-Whitestone Bridge", "tag_type": "bridge"},
    "whitestone bridge": {"tag": "Bronx-Whitestone Bridge", "tag_type": "bridge"},
    "triborough bridge": {"tag": "RFK Bridge", "tag_type": "bridge"},
    "rfk bridge": {"tag": "RFK Bridge", "tag_type": "bridge"},
    "robert f. kennedy bridge": {"tag": "RFK Bridge", "tag_type": "bridge"},
    "marine parkway-gil hodges memorial bridge": {"tag": "Marine Parkway-Gil Hodges Bridge", "tag_type": "bridge"},
    "marine parkway bridge": {"tag": "Marine Parkway-Gil Hodges Bridge", "tag_type": "bridge"},
    "cross bay veterans memorial bridge": {"tag": "Cross Bay Veterans Memorial Bridge", "tag_type": "bridge"},
    "cross bay bridge": {"tag": "Cross Bay Veterans Memorial Bridge", "tag_type": "bridge"},
    "goethals bridge": {"tag": "Goethals Bridge", "tag_type": "bridge"},
    "outerbridge crossing": {"tag": "Outerbridge Crossing", "tag_type": "bridge"},
    "bayonne bridge": {"tag": "Bayonne Bridge", "tag_type": "bridge"},
    "alexander hamilton bridge": {"tag": "Alexander Hamilton Bridge", "tag_type": "bridge"},
    "washington bridge": {"tag": "Washington Bridge", "tag_type": "bridge"},
    "willis avenue bridge": {"tag": "Willis Avenue Bridge", "tag_type": "bridge"},
    "third avenue bridge": {"tag": "Third Avenue Bridge", "tag_type": "bridge"},
    "madison avenue bridge": {"tag": "Madison Avenue Bridge", "tag_type": "bridge"},
    "university heights bridge": {"tag": "University Heights Bridge", "tag_type": "bridge"},
    "holland tunnel": {"tag": "Holland Tunnel", "tag_type": "tunnel"},
    "lincoln tunnel": {"tag": "Lincoln Tunnel", "tag_type": "tunnel"},
    "queens midtown tunnel": {"tag": "Queens Midtown Tunnel", "tag_type": "tunnel"},
    "brooklyn battery tunnel": {"tag": "Brooklyn Battery Tunnel", "tag_type": "tunnel"},
    "hugh l. carey tunnel": {"tag": "Brooklyn Battery Tunnel", "tag_type": "tunnel"},
    "times square": {"tag": "Times Square", "tag_type": "landmark"},
    "empire state building": {"tag": "Empire State Building", "tag_type": "landmark"},
    "one world trade center": {"tag": "One World Trade Center", "tag_type": "landmark"},
    "world trade center": {"tag": "One World Trade Center", "tag_type": "landmark"},
    "rockefeller center": {"tag": "Rockefeller Center", "tag_type": "landmark"},
    "central park": {"tag": "Central Park", "tag_type": "landmark"},
    "statue of liberty": {"tag": "Statue of Liberty", "tag_type": "landmark"},
    "yankee stadium": {"tag": "Yankee Stadium", "tag_type": "landmark"},
    "citi field": {"tag": "Citi Field", "tag_type": "landmark"},
    "metlife stadium": {"tag": "MetLife Stadium", "tag_type": "landmark"},
    "barclays center": {"tag": "Barclays Center", "tag_type": "landmark"},
    "madison square garden": {"tag": "Madison Square Garden", "tag_type": "landmark"},
    "grand central terminal": {"tag": "Grand Central Terminal", "tag_type": "landmark"},
    "high line": {"tag": "The High Line", "tag_type": "landmark"},
    "hudson yards": {"tag": "Hudson Yards", "tag_type": "landmark"},
    "coney island": {"tag": "Coney Island", "tag_type": "landmark"},
    "flushing meadows": {"tag": "Flushing Meadows", "tag_type": "landmark"},
    "jfk": {"tag": "JFK Airport", "tag_type": "landmark"},
    "jfk airport": {"tag": "JFK Airport", "tag_type": "landmark"},
    "lga": {"tag": "LaGuardia Airport", "tag_type": "landmark"},
    "laguardia": {"tag": "LaGuardia Airport", "tag_type": "landmark"},
    "laguardia airport": {"tag": "LaGuardia Airport", "tag_type": "landmark"},
    "newark airport": {"tag": "Newark Liberty International Airport", "tag_type": "landmark"},
    "ewr": {"tag": "Newark Liberty International Airport", "tag_type": "landmark"},
    "united states": {"tag": "United States", "tag_type": "country"},
    "usa": {"tag": "United States", "tag_type": "country"},
}

# Real road signage almost always abbreviates -- "BELT PKWY" not "Belt Parkway".
# Derive abbreviated aliases automatically instead of hand-typing every variant.
_ABBREV = {" parkway": " pkwy", " expressway": " expy"}
for _key, _entry in list(CANONICAL.items()):
    for _long, _short in _ABBREV.items():
        if _key.endswith(_long):
            _alias = _key[: -len(_long)] + _short
            CANONICAL.setdefault(_alias, _entry)
del _key, _entry, _long, _short, _alias

# Confidence per tag_type when matched as a bare keyword hit (no route/street regex structure).
KEYWORD_MATCH_CONFIDENCE: dict[str, float] = {
    "landmark": 0.7,
    "bridge": 0.7,
    "tunnel": 0.7,
    "highway": 0.68,
    "borough": 0.6,
    "city": 0.6,
    "state": 0.55,
    "country": 0.5,
    "neighborhood": 0.55,
}


def normalize_tag(raw: str) -> dict[str, str] | None:
    key = re.sub(r"\s+", " ", (raw or "").strip().lower())
    if not key:
        return None
    if key in CANONICAL:
        return dict(CANONICAL[key])
    # pass-through title case for unknown, typed as scene/neighborhood cautiously
    return {"tag": raw.strip(), "tag_type": "neighborhood"}


def tags_from_summary(summary: dict[str, Any], *, confidence: float, source: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    mapping = [
        ("country", "country"),
        ("state", "state"),
        ("city", "city"),
        ("primary_route", "highway"),
    ]
    for field, default_type in mapping:
        val = summary.get(field)
        if not val:
            continue
        n = normalize_tag(str(val))
        if not n:
            continue
        out.append(
            {
                "tag": n["tag"],
                "tag_type": n.get("tag_type") or default_type,
                "confidence": confidence,
                "source": source,
            }
        )
    for b in summary.get("boroughs") or []:
        n = normalize_tag(str(b))
        if n:
            out.append({"tag": n["tag"], "tag_type": "borough", "confidence": confidence, "source": source})
    # dedupe by tag
    seen: set[str] = set()
    uniq = []
    for t in out:
        if t["tag"] in seen:
            continue
        seen.add(t["tag"])
        uniq.append(t)
    return uniq
