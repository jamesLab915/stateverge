"""EDIT_STORY_ARC — journey narrative from route timeline (not independent 5s clips)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

STORY_PHASES = (
    "ORIGIN",
    "TRAVEL",
    "APPROACH",
    "TRANSITION",
    "HIGHLIGHT",
    "DEPARTURE",
    "DESTINATION",
)


def build_edit_story_arc(
    *,
    duration_sec: float,
    timeline: dict[str, Any],
    events: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Map journey into story phases.
    Understand: where we came from / where going / entering / leaving.
    """
    entries = list(timeline.get("entries") or [])
    phases: list[dict[str, Any]] = []

    def phase(name: str, start: float, end: float, note: str) -> None:
        if end <= start:
            return
        phases.append(
            {
                "phase": name,
                "start": round(start, 3),
                "end": round(end, 3),
                "duration": round(end - start, 3),
                "note": note,
            }
        )

    if duration_sec <= 0:
        return {"schema": "EDIT_STORY_ARC_v1", "phases": [], "from": None, "to": None}

    origin_label = "UNKNOWN"
    dest_label = "UNKNOWN"
    for e in entries:
        if e.get("location") and e.get("location") != "UNKNOWN":
            origin_label = e["location"]
            break
    for e in reversed(entries):
        if e.get("location") and e.get("location") != "UNKNOWN":
            dest_label = e["location"]
            break
    if origin_label == "UNKNOWN" and entries:
        origin_label = entries[0]["location"]
    if dest_label == "UNKNOWN" and entries:
        dest_label = entries[-1]["location"]

    # Boundaries from events
    approach_t = None
    transition_spans: list[tuple[float, float, str]] = []
    highlight_spans: list[tuple[float, float, str]] = []
    for e in events:
        et = e["event_type"]
        ts = float(e["timestamp"])
        if et in ("BRIDGE_APPROACH", "TUNNEL_APPROACH", "LANDMARK_APPROACH", "DESTINATION_APPROACH"):
            approach_t = ts if approach_t is None else min(approach_t, ts)
        if et in ("BRIDGE_ENTER", "BRIDGE_EXIT", "TUNNEL_ENTER", "TUNNEL_EXIT", "BOROUGH_CHANGE", "HIGHWAY_ENTER", "HIGHWAY_EXIT"):
            transition_spans.append((max(0, ts - 5), min(duration_sec, ts + 8), et))
        if et in ("BRIDGE_CROSSING", "LANDMARK_VISIBLE"):
            highlight_spans.append((max(0, ts - 8), min(duration_sec, ts + 12), et))

    # Default arcs by time if few events
    t0, t1 = 0.0, duration_sec
    origin_end = min(duration_sec * 0.08, 60.0)
    dest_start = max(duration_sec * 0.90, duration_sec - 90.0)

    phase("ORIGIN", t0, origin_end, f"from={origin_label}")
    cursor = origin_end

    # Insert chronological special spans
    specials = sorted(transition_spans + highlight_spans, key=lambda x: x[0])
    for a, b, note in specials:
        if a > cursor + 1:
            mid_note = "TRAVEL"
            # if near approach
            if approach_t is not None and a >= approach_t - 30:
                mid_note = "APPROACH"
            phase(mid_note if mid_note != "APPROACH" else "TRAVEL", cursor, a, "continuing journey")
            if mid_note == "APPROACH" and approach_t is not None:
                phase("APPROACH", max(cursor, approach_t - 25), a, "approaching transition/highlight")
        name = "HIGHLIGHT" if "CROSSING" in note or "VISIBLE" in note else "TRANSITION"
        if "EXIT" in note or "DEPART" in note:
            name = "DEPARTURE"
        phase(name, max(cursor, a), max(a, b), note)
        cursor = max(cursor, b)

    if cursor < dest_start:
        phase("TRAVEL", cursor, dest_start, "main route travel")
        cursor = dest_start
    phase("DESTINATION", cursor, t1, f"to={dest_label}")

    # Merge tiny fragments
    merged: list[dict[str, Any]] = []
    for p in phases:
        if merged and merged[-1]["phase"] == p["phase"] and abs(merged[-1]["end"] - p["start"]) < 1.0:
            merged[-1]["end"] = p["end"]
            merged[-1]["duration"] = round(merged[-1]["end"] - merged[-1]["start"], 3)
        elif p["duration"] < 2 and merged:
            merged[-1]["end"] = p["end"]
            merged[-1]["duration"] = round(merged[-1]["end"] - merged[-1]["start"], 3)
        else:
            merged.append(p)

    return {
        "schema": "EDIT_STORY_ARC_v1",
        "from": origin_label,
        "to": dest_label,
        "phases": merged,
        "narrative": {
            "where_from": origin_label,
            "where_going": dest_label,
            "entering": [e for e in events if e["event_type"].endswith("_ENTER") or e["event_type"].endswith("_APPROACH")],
            "leaving": [e for e in events if e["event_type"].endswith("_EXIT") or e["event_type"] == "LANDMARK_PASS"],
        },
    }


def write_story_arc(arc: dict[str, Any], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "EDIT_STORY_ARC.json"
    path.write_text(json.dumps(arc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [f"EDIT_STORY_ARC  from={arc.get('from')} → to={arc.get('to')}", ""]
    for p in arc.get("phases") or []:
        lines.append(f"{p['start']:.0f}–{p['end']:.0f}s  {p['phase']:12}  {p.get('note')}")
    (out_dir / "EDIT_STORY_ARC.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def story_phase_at(arc: dict[str, Any], t: float) -> str:
    for p in arc.get("phases") or []:
        if float(p["start"]) <= t <= float(p["end"]):
            return str(p["phase"])
    return "TRAVEL"
