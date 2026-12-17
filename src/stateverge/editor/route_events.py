"""Structured ROUTE_EVENTS for driving journey narrative."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

EVENT_TYPES = (
    "START",
    "ROAD_CHANGE",
    "HIGHWAY_ENTER",
    "HIGHWAY_EXIT",
    "BRIDGE_APPROACH",
    "BRIDGE_ENTER",
    "BRIDGE_CROSSING",
    "BRIDGE_EXIT",
    "TUNNEL_APPROACH",
    "TUNNEL_ENTER",
    "TUNNEL_EXIT",
    "BOROUGH_CHANGE",
    "CITY_CHANGE",
    "LANDMARK_APPROACH",
    "LANDMARK_VISIBLE",
    "LANDMARK_PASS",
    "DESTINATION_APPROACH",
    "END",
)


def _is_highway(label: str, kind: str, road: Any = None) -> bool:
    u = f"{label or ''} {road or ''}".upper()
    return any(
        x in u
        for x in ("I-", "HWY", "EXPWY", "EXPRESSWAY", "PKWY", "FDR", "BQE", "LIE", "GCP", "DEEGAN")
    ) or kind == "route" and any(x in u for x in ("I-", "EXP", "DEEGAN"))


def detect_route_events(
    timeline: dict[str, Any],
    *,
    duration_sec: float,
) -> list[dict[str, Any]]:
    """Derive route events from ROUTE_TIMELINE transitions — no invented places."""
    entries = list(timeline.get("entries") or [])
    events: list[dict[str, Any]] = []
    if not entries:
        return events

    def add(
        ts: float,
        etype: str,
        loc: str,
        road: Any,
        direction: Any,
        conf: float,
        evidence: Any,
        *,
        evidence_list: list[dict[str, Any]] | None = None,
    ) -> None:
        # Do not emit structural events for UNKNOWN locations (except START/END)
        if etype not in ("START", "END", "DESTINATION_APPROACH") and (not loc or loc == "UNKNOWN"):
            return
        if conf < 0.45 and etype not in ("START", "END"):
            return
        ev_list = evidence_list
        if ev_list is None:
            ev_list = [{"note": evidence}] if isinstance(evidence, str) else (evidence or [])
        events.append(
            {
                "timestamp": round(ts, 3),
                "event_type": etype,
                "location": loc,
                "road": road,
                "direction": direction,
                "confidence": round(conf, 3),
                "evidence": evidence if isinstance(evidence, str) else (ev_list[0].get("note") if ev_list else ""),
                "evidence_items": ev_list,
            }
        )

    first = entries[0]
    add(float(first["start"]), "START", first["location"], first.get("road"), first.get("direction"),
        float(first.get("confidence") or 0), "timeline_start")

    for i, cur in enumerate(entries):
        prev = entries[i - 1] if i else None
        nxt = entries[i + 1] if i + 1 < len(entries) else None
        kind = str(cur.get("kind") or "")
        loc = str(cur.get("location") or "UNKNOWN")
        conf = float(cur.get("confidence") or 0)
        start = float(cur["start"])
        end = float(cur["end"])
        mid = (start + end) / 2

        if prev and prev.get("location") != loc and loc != "UNKNOWN" and prev.get("location") != "UNKNOWN":
            add(
                start,
                "ROAD_CHANGE",
                loc,
                cur.get("road"),
                cur.get("direction"),
                conf,
                f"{prev.get('location')}→{loc}",
                evidence_list=(cur.get("evidence") or []) + [{"note": f"{prev.get('location')}→{loc}"}],
            )

        if prev and prev.get("borough") and cur.get("borough") and prev.get("borough") != cur.get("borough"):
            add(start, "BOROUGH_CHANGE", str(cur.get("borough")), cur.get("road"), cur.get("direction"),
                conf, f"{prev.get('borough')}→{cur.get('borough')}")

        # Bridge lifecycle
        if kind == "bridge" or "bridge" in loc.lower():
            # approach = previous non-bridge window
            if prev and str(prev.get("kind")) != "bridge":
                add(max(0.0, start - min(20.0, float(prev.get("duration") or 10))), "BRIDGE_APPROACH",
                    loc, cur.get("road"), cur.get("direction"), conf * 0.9, "pre_bridge")
                add(start, "BRIDGE_ENTER", loc, cur.get("road"), cur.get("direction"), conf, "bridge_enter")
            add(mid, "BRIDGE_CROSSING", loc, cur.get("road"), cur.get("direction"), conf, "bridge_mid")
            if nxt and str(nxt.get("kind")) != "bridge":
                add(end, "BRIDGE_EXIT", loc, cur.get("road"), cur.get("direction"), conf, "bridge_exit")

        # Tunnel lifecycle — also honor tunnel field on highway spans (underpass)
        tunnel_name = cur.get("tunnel")
        if kind == "tunnel" or "tunnel" in loc.lower() or tunnel_name:
            tloc = tunnel_name or loc
            if prev and not (prev.get("tunnel") or str(prev.get("kind")) == "tunnel"):
                add(max(0.0, start - min(20.0, float(prev.get("duration") or 10))), "TUNNEL_APPROACH",
                    tloc, cur.get("road"), cur.get("direction"), conf * 0.9, "pre_tunnel",
                    evidence_list=cur.get("evidence") or [])
                add(start, "TUNNEL_ENTER", tloc, cur.get("road"), cur.get("direction"), conf, "tunnel_enter",
                    evidence_list=cur.get("evidence") or [])
            if nxt and not (nxt.get("tunnel") or str(nxt.get("kind")) == "tunnel"):
                add(end, "TUNNEL_EXIT", tloc, cur.get("road"), cur.get("direction"), conf, "tunnel_exit",
                    evidence_list=cur.get("evidence") or [])

        # Highway enter/exit
        hw = _is_highway(loc, kind, cur.get("road") or cur.get("route"))
        prev_hw = _is_highway(str(prev.get("location") or ""), str(prev.get("kind") or ""), (prev.get("road") or prev.get("route")) if prev else None) if prev else False
        if hw and not prev_hw:
            add(start, "HIGHWAY_ENTER", loc, cur.get("road") or cur.get("route"), cur.get("direction"), conf, "highway_enter",
                evidence_list=cur.get("evidence") or [])
        if prev_hw and not hw and prev:
            add(start, "HIGHWAY_EXIT", str(prev.get("location")), prev.get("road") or prev.get("route"), prev.get("direction"),
                float(prev.get("confidence") or 0), "highway_exit",
                evidence_list=prev.get("evidence") or [])

        # Exit / road landmark (Jerome Ave style)
        if (
            (kind == "road" and loc != "UNKNOWN")
            or "exit" in loc.lower()
            or (cur.get("road") and "ave" in str(cur.get("road") or "").lower() and hw)
        ):
            road_lab = cur.get("road") or loc
            add(start, "LANDMARK_APPROACH", road_lab, cur.get("road"), cur.get("direction"), conf * 0.9, "road_exit_approach",
                evidence_list=cur.get("evidence") or [])
            add(mid, "LANDMARK_VISIBLE", road_lab, cur.get("road"), cur.get("direction"), conf, "road_sign_visible",
                evidence_list=cur.get("evidence") or [])

        if prev and prev.get("borough") and cur.get("borough") and prev.get("borough") != cur.get("borough"):
            add(start, "BOROUGH_CHANGE", str(cur.get("borough")), cur.get("road"), cur.get("direction"),
                conf, f"{prev.get('borough')}→{cur.get('borough')}",
                evidence_list=cur.get("evidence") or [])

        # Landmark
        if kind == "landmark" and loc != "UNKNOWN":
            if prev and str(prev.get("kind")) != "landmark":
                add(max(0.0, start - 10.0), "LANDMARK_APPROACH", loc, cur.get("road"), cur.get("direction"),
                    conf * 0.85, "pre_landmark")
            add(mid, "LANDMARK_VISIBLE", loc, cur.get("road"), cur.get("direction"), conf, "landmark_visible")
            if nxt and str(nxt.get("kind")) != "landmark":
                add(end, "LANDMARK_PASS", loc, cur.get("road"), cur.get("direction"), conf, "landmark_pass")

    last = entries[-1]
    # destination approach ~ last 8% if known
    if duration_sec > 0:
        dest_t = max(0.0, duration_sec * 0.92)
        add(dest_t, "DESTINATION_APPROACH", last["location"], last.get("road"), last.get("direction"),
            float(last.get("confidence") or 0), "late_journey")
    add(float(last["end"]), "END", last["location"], last.get("road"), last.get("direction"),
        float(last.get("confidence") or 0), "timeline_end")

    # de-dupe near-identical
    events.sort(key=lambda e: (e["timestamp"], e["event_type"]))
    out: list[dict[str, Any]] = []
    for e in events:
        if out and out[-1]["event_type"] == e["event_type"] and abs(out[-1]["timestamp"] - e["timestamp"]) < 2.0:
            continue
        out.append(e)
    return out


def write_route_events(events: list[dict[str, Any]], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "ROUTE_EVENTS.json"
    path.write_text(json.dumps({"schema": "ROUTE_EVENTS_v1", "events": events}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = ["ROUTE_EVENTS", ""]
    for e in events:
        lines.append(
            f"{e['timestamp']:.1f}s  {e['event_type']:22}  {e.get('location')}  "
            f"road={e.get('road') or '-'}  conf={e.get('confidence')}  ({e.get('evidence')})"
        )
    (out_dir / "ROUTE_EVENTS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
