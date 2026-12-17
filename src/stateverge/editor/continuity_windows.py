"""Continuity windows from real ROUTE_EVENTS — approach→enter→cross→exit units."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from stateverge.editor.route_continuity import apply_route_continuity_protection, _severe_technical_failure

WINDOW_GROUPS = [
    ("BRIDGE_APPROACH", "BRIDGE_ENTER", "BRIDGE_CROSSING", "BRIDGE_EXIT"),
    ("TUNNEL_APPROACH", "TUNNEL_ENTER", "TUNNEL_EXIT"),
    ("HIGHWAY_ENTER", "HIGHWAY_EXIT"),
    ("LANDMARK_APPROACH", "LANDMARK_VISIBLE", "LANDMARK_PASS"),
    ("BOROUGH_CHANGE",),
    ("DESTINATION_APPROACH", "END"),
    ("START",),
]


def build_continuity_windows(events: list[dict[str, Any]], *, pad_sec: float = 12.0) -> list[dict[str, Any]]:
    """Group related route events into CONTINUITY WINDOW narrative units."""
    by_type = {e.get("event_type"): e for e in events}
    windows: list[dict[str, Any]] = []
    used = set()

    # Explicit bridge/tunnel chains by proximity
    for chain in WINDOW_GROUPS:
        present = [by_type[t] for t in chain if t in by_type]
        if not present:
            continue
        # also gather same-prefix events near first
        times = [float(e["timestamp"]) for e in present]
        loc = present[0].get("location")
        nearby = [
            e for e in events
            if e.get("event_type") in chain
            or (
                str(e.get("event_type") or "").split("_")[0] == str(chain[0]).split("_")[0]
                and abs(float(e["timestamp"]) - times[0]) <= 90
            )
        ]
        if not nearby:
            nearby = present
        ts = [float(e["timestamp"]) for e in nearby]
        key = (min(ts), max(ts), loc, chain[0])
        if key in used:
            continue
        used.add(key)
        primary = max(nearby, key=lambda e: float(e.get("confidence") or 0))
        windows.append(
            {
                "window_id": f"cw{len(windows):03d}",
                "protected_event": primary.get("event_type"),
                "location": loc,
                "road": primary.get("road"),
                "window_start": round(max(0.0, min(ts) - pad_sec), 3),
                "window_end": round(max(ts) + pad_sec, 3),
                "events": [e.get("event_type") for e in nearby],
                "confidence": primary.get("confidence"),
                "evidence": primary.get("evidence"),
                "reason": (
                    f"Maintains {loc or 'route'} continuity across "
                    + " → ".join(str(e.get("event_type")) for e in sorted(nearby, key=lambda x: float(x["timestamp"])))
                ),
            }
        )
    windows.sort(key=lambda w: float(w["window_start"]))
    return windows


def apply_continuity_windows(
    segments: list[dict[str, Any]],
    windows: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Apply KEEP_FOR_CONTINUITY with explicit reason / protected_event / window bounds."""
    out = [dict(s) for s in segments]
    protected_dur = 0.0
    cuts_prevented = 0
    for i, seg in enumerate(out):
        mid = (float(seg.get("start_time") or 0) + float(seg.get("end_time") or 0)) / 2
        hit = None
        for w in windows:
            if float(w["window_start"]) <= mid <= float(w["window_end"]):
                hit = w
                break
        if not hit:
            continue
        if _severe_technical_failure(seg):
            out[i]["reasons"] = list(out[i].get("reasons") or []) + [
                "continuity_window_but_severe_technical→allow_REMOVE"
            ]
            continue
        prev_dec = out[i].get("decision")
        out[i]["keep_for_continuity"] = True
        out[i]["continuity_protected"] = True
        out[i]["continuity_window"] = {
            "window_id": hit.get("window_id"),
            "protected_event": hit.get("protected_event"),
            "window_start": hit.get("window_start"),
            "window_end": hit.get("window_end"),
            "reason": hit.get("reason"),
        }
        reasons = list(out[i].get("reasons") or [])
        reasons.append("KEEP_FOR_CONTINUITY")
        reasons.append(f"protected_event:{hit.get('protected_event')}")
        reasons.append(str(hit.get("reason") or "")[:160])
        out[i]["reasons"] = list(dict.fromkeys(reasons))
        if prev_dec == "REMOVE":
            out[i]["decision"] = "PROTECTED"
            cuts_prevented += 1
            out[i]["reasons"].append("route_event_cut_prevented")
        protected_dur += float(seg.get("duration") or 0)
    meta = {
        "continuity_windows": len(windows),
        "keep_for_continuity_duration_sec": round(protected_dur, 2),
        "route_event_cuts_prevented": cuts_prevented,
    }
    return out, meta


def write_continuity_windows(windows: list[dict[str, Any]], meta: dict[str, Any], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "CONTINUITY_WINDOWS.json"
    path.write_text(
        json.dumps({"schema": "CONTINUITY_WINDOWS_v1", "windows": windows, "meta": meta}, indent=2, ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )
    lines = ["CONTINUITY_WINDOWS", f"meta={meta}", ""]
    for w in windows:
        lines.append(
            f"{w['window_id']} {w['window_start']:.0f}–{w['window_end']:.0f}s  "
            f"event={w.get('protected_event')}  loc={w.get('location')}  {w.get('reason')}"
        )
    (out_dir / "CONTINUITY_WINDOWS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
