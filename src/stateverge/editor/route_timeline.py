"""ROUTE_TIMELINE — route understanding without guessing.

UNKNOWN is allowed and preferred over fabricated place names.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


MIN_LABEL_CONF = 0.55


def _label_for_segment(seg: dict[str, Any]) -> tuple[str, float, str]:
    """Return (label, confidence, kind). Never invent places."""
    conf = float(seg.get("geo_confidence") or 0)
    # Prefer explicit structural labels
    if seg.get("bridge") and conf >= 0.45:
        return str(seg["bridge"]), max(conf, 0.55), "bridge"
    if seg.get("tunnel") and conf >= 0.45:
        return str(seg["tunnel"]), max(conf, 0.55), "tunnel"
    if seg.get("landmarks"):
        lm = str(seg["landmarks"]).split(",")[0].strip()
        if lm and conf >= MIN_LABEL_CONF:
            return lm, conf, "landmark"
    if seg.get("route") and conf >= MIN_LABEL_CONF:
        return str(seg["route"]), conf, "route"
    if seg.get("road_name") and conf >= MIN_LABEL_CONF:
        return str(seg["road_name"]), conf, "road"
    if seg.get("borough") and conf >= MIN_LABEL_CONF:
        return str(seg["borough"]), conf, "borough"
    if seg.get("location") and conf >= MIN_LABEL_CONF:
        # only if location looks like a real place string with evidence
        loc = str(seg["location"]).split("·")[0].strip()
        if loc and loc.lower() not in ("unknown", "none", "-"):
            return loc, conf, "location"
    return "UNKNOWN", 0.0, "unknown"


def build_route_timeline(segments: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Build ROUTE_TIMELINE from enriched segments.
    Collapses consecutive same labels; keeps UNKNOWN spans explicit.
    """
    rows: list[dict[str, Any]] = []
    unknown_sec = 0.0
    known_sec = 0.0

    for seg in segments:
        label, conf, kind = _label_for_segment(seg)
        dur = float(seg.get("duration") or 0)
        if label == "UNKNOWN":
            unknown_sec += dur
        else:
            known_sec += dur
        entry = {
            "start": float(seg.get("start_time") or 0),
            "end": float(seg.get("end_time") or 0),
            "duration": dur,
            "location": label,
            "road": seg.get("road_name") or seg.get("route"),
            "route": seg.get("route"),
            "direction": seg.get("direction"),
            "borough": seg.get("borough"),
            "kind": kind,
            "confidence": round(conf, 3),
            "segment_id": seg.get("segment_id"),
            "evidence": {
                "geo_confidence": seg.get("geo_confidence"),
                "ocr_evidence": seg.get("ocr_evidence"),
                "landmarks": seg.get("landmarks"),
                "bridge": seg.get("bridge"),
                "tunnel": seg.get("tunnel"),
                "sources": ((seg.get("place_evidence") or {}).get("sources") or []),
            },
        }
        if rows and rows[-1]["location"] == label and abs(rows[-1]["end"] - entry["start"]) <= 1.5:
            # merge adjacent identical labels
            rows[-1]["end"] = entry["end"]
            rows[-1]["duration"] = round(rows[-1]["end"] - rows[-1]["start"], 3)
            rows[-1]["confidence"] = round(max(rows[-1]["confidence"], conf), 3)
            rows[-1]["segment_ids"] = list(rows[-1].get("segment_ids") or [rows[-1].get("segment_id")]) + [
                seg.get("segment_id")
            ]
        else:
            entry["segment_ids"] = [seg.get("segment_id")]
            rows.append(entry)

    total = unknown_sec + known_sec
    return {
        "schema": "ROUTE_TIMELINE_v1",
        "entries": rows,
        "unknown_sec": round(unknown_sec, 2),
        "known_sec": round(known_sec, 2),
        "unknown_pct": round(100.0 * unknown_sec / max(1.0, total), 2),
        "rules": {
            "no_guessing": True,
            "unknown_allowed": True,
            "min_label_confidence": MIN_LABEL_CONF,
        },
    }


def write_route_timeline(timeline: dict[str, Any], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "ROUTE_TIMELINE.json"
    path.write_text(json.dumps(timeline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # human readable
    lines = ["ROUTE_TIMELINE", f"unknown_pct={timeline.get('unknown_pct')}%", ""]
    for e in timeline.get("entries") or []:
        lines.append(
            f"{e['start']:.0f}–{e['end']:.0f}s  {e['location']}"
            f"  road={e.get('road') or '-'}  dir={e.get('direction') or '-'}"
            f"  conf={e.get('confidence')}  kind={e.get('kind')}"
        )
    (out_dir / "ROUTE_TIMELINE.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
