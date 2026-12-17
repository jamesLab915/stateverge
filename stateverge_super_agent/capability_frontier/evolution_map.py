"""Build / update AI_EVOLUTION_MAP from capability events."""

from __future__ import annotations

from typing import Any

from stateverge_super_agent.intelligence.utils import utc_now


def update_evolution_map(
    existing: dict[str, Any] | None,
    events: list[dict[str, Any]],
    *,
    replace: bool = False,
) -> dict[str, Any]:
    if replace or not existing:
        root: dict[str, Any] = {"version": "0.2.0", "capabilities": {}, "updated_at": None}
    else:
        root = existing
    caps = root.setdefault("capabilities", {})
    if replace:
        caps.clear()
    for ev in events:
        cat = ev.get("capability_category") or "UNKNOWN"
        bucket = caps.setdefault(
            cat,
            {"capability": cat, "timeline": [], "latest_event_id": None, "event_count": 0},
        )
        entry = {
            "capability_event_id": ev["capability_event_id"],
            "event_name": ev.get("event_name"),
            "organization": ev.get("organization"),
            "delta_type": ev.get("delta_type"),
            "old_state": ev.get("old_state"),
            "new_state": ev.get("new_state"),
            "release_date": ev.get("release_date"),
            "observed_at": ev.get("observed_at"),
            "confidence": ev.get("confidence"),
            "commercial_threshold_signal": ev.get("commercial_threshold_signal"),
            "evidence_ids": ev.get("evidence_ids"),
            "lineage_id": ev.get("lineage_id"),
        }
        # avoid duplicate event ids
        if any(t.get("capability_event_id") == entry["capability_event_id"] for t in bucket["timeline"]):
            continue
        bucket["timeline"].append(entry)
        bucket["timeline"].sort(key=lambda x: x.get("release_date") or x.get("observed_at") or "")
        bucket["latest_event_id"] = bucket["timeline"][-1]["capability_event_id"]
        bucket["event_count"] = len(bucket["timeline"])
    root["updated_at"] = utc_now()
    root["capability_count"] = len(caps)
    root["total_events"] = sum(c.get("event_count", 0) for c in caps.values())
    return root
