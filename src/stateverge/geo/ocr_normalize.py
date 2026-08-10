"""OCR / road-sign text normalization — candidates only, never hard facts alone."""

from __future__ import annotations

import re
from typing import Any

from stateverge.geo.tags import normalize_tag

ROUTE_RE = re.compile(r"\b(?:I|US|NY|NJ|CT|PA)[-\s]?(\d{1,3})\b", re.I)
EXIT_RE = re.compile(r"\bEXIT\s*(\d+[A-Z]?)\b", re.I)
STREET_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9.'\-]+(?:\s+[A-Z][A-Za-z0-9.'\-]+){0,4})\s+"
    r"(AVE|AVENUE|ST|STREET|BLVD|BOULEVARD|RD|ROAD|PKWY|PARKWAY|EXPY|EXPRESSWAY|DR|DRIVE|HWY|HIGHWAY)\b",
    re.I,
)

LANDMARK_HINTS = [
    "times square",
    "empire state",
    "world trade",
    "brooklyn bridge",
    "manhattan bridge",
    "williamsburg bridge",
    "verrazzano",
    "queensboro",
    "george washington",
    "holland tunnel",
    "lincoln tunnel",
    "queens midtown",
    "battery tunnel",
    "jfk",
    "laguardia",
]


def normalize_ocr_text(raw: str) -> dict[str, Any]:
    text = re.sub(r"\s+", " ", (raw or "").strip())
    out: dict[str, Any] = {
        "raw_text": raw,
        "normalized_text": text,
        "detection_type": "street_sign",
        "candidates": [],
        "confidence": 0.0,
    }
    if not text:
        return out
    low = text.lower()

    for lm in LANDMARK_HINTS:
        if lm in low:
            n = normalize_tag(lm)
            if n:
                out["detection_type"] = "landmark" if n["tag_type"] == "landmark" else n["tag_type"]
                out["normalized_text"] = n["tag"]
                out["candidates"].append({"tag": n["tag"], "tag_type": n["tag_type"], "confidence": 0.7})
                out["confidence"] = 0.7
                return out

    m = ROUTE_RE.search(text)
    if m:
        prefix = m.group(0).upper().replace(" ", "-")
        prefix = re.sub(r"(I|US|NY|NJ|CT|PA)-?", lambda x: x.group(1).upper() + "-", prefix, count=1)
        # cleaner
        mm = re.match(r"(?i)(I|US|NY|NJ|CT|PA)[-\s]?(\d{1,3})", text[m.start() :])
        if mm:
            route = f"{mm.group(1).upper()}-{mm.group(2)}"
            out["detection_type"] = "route_number"
            out["normalized_text"] = route
            out["candidates"].append({"tag": route, "tag_type": "highway", "confidence": 0.78})
            out["confidence"] = 0.78
            return out

    m = EXIT_RE.search(text)
    if m:
        out["detection_type"] = "exit_sign"
        out["normalized_text"] = f"Exit {m.group(1).upper()}"
        out["candidates"].append({"tag": out["normalized_text"], "tag_type": "road", "confidence": 0.6})
        out["confidence"] = 0.6
        return out

    m = STREET_RE.search(text)
    if m:
        name = f"{m.group(1).title()} {m.group(2).title()}"
        out["detection_type"] = "street_sign"
        out["normalized_text"] = name
        out["candidates"].append({"tag": name, "tag_type": "road", "confidence": 0.55})
        out["confidence"] = 0.55  # street OCR alone is candidate
        return out

    if "tunnel" in low:
        out["detection_type"] = "tunnel"
        out["confidence"] = 0.5
    elif "bridge" in low:
        out["detection_type"] = "bridge"
        out["confidence"] = 0.5
    return out
