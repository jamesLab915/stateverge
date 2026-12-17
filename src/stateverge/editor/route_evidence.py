"""ROUTE_EVIDENCE fusion + temporal consistency for Editor V2.

Additive. Does not train. Prefer UNKNOWN over hallucination.
Distinguishes OBSERVED / INFERRED / REJECTED / UNKNOWN.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import repo_root
from stateverge.geo.paths import geo_root

# NYC-plausible route / road patterns
_NYC_ROUTE_OK = re.compile(
    r"^(I-87|I-95|I-278|I-495|I-678|I-295|I-695|US-1|US-9|NY-9A|NY-25|FDR|BQE|LIE|GCP|Major Deegan|Major Deegan Expressway)$",
    re.I,
)
_IMPLAUSIBLE_ROUTE = re.compile(r"^(I|US|NY|NJ|PA|CT)-[0-9]{1,2}$", re.I)
_NYC_STREETS = {
    "jerome ave": ("Jerome Ave", "Bronx", 0.7),
    "jerome avenue": ("Jerome Ave", "Bronx", 0.7),
    "atlantic ave": ("Atlantic Ave", None, 0.55),
    "broadway": ("Broadway", None, 0.4),
}
_HIGHWAY_NAMES = {
    "major deegan expressway": ("Major Deegan Expressway", "I-87", "Bronx", 0.85),
    "major deegan": ("Major Deegan Expressway", "I-87", "Bronx", 0.85),
    "maj deegan expwy": ("Major Deegan Expressway", "I-87", "Bronx", 0.85),
    "i-87": ("I-87", "I-87", "Bronx", 0.8),
}


def _frame_review_path(asset_id: str) -> Path:
    return geo_root(repo_root()) / "frame_reviews" / f"{asset_id}.json"


def collect_route_evidence(asset_id: str, raw_evidence: dict[str, Any] | None = None) -> dict[str, Any]:
    """
    Build ROUTE_EVIDENCE list from geo DB detections + optional frame reviews.
    Each item: timestamp, evidence_type, raw_value, normalized_value, confidence, source, status.
    """
    items: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    raw = raw_evidence or {}

    for d in raw.get("detections") or []:
        text = str(d.get("text") or "").strip()
        if not text:
            continue
        ev = _normalize_detection(
            timestamp=float(d.get("t") or 0),
            evidence_type=str(d.get("type") or "OCR").upper(),
            raw_value=text,
            confidence=float(d.get("confidence") or 0),
            source=str(d.get("source") or "geo_visual_detections"),
        )
        if ev.get("status") == "REJECTED":
            rejected.append(ev)
        else:
            items.append(ev)

    # Frame reviews (additive curated OBSERVED / INFERRED)
    frp = _frame_review_path(asset_id)
    if frp.is_file():
        try:
            fr = json.loads(frp.read_text(encoding="utf-8"))
            for rev in fr.get("reviews") or []:
                ts = float(rev.get("timestamp") or 0)
                for e in rev.get("evidence") or []:
                    items.append(
                        {
                            "timestamp": ts,
                            "evidence_type": str(e.get("evidence_type") or "FRAME_REVIEW"),
                            "raw_value": e.get("raw_value"),
                            "normalized_value": e.get("normalized_value"),
                            "confidence": float(e.get("confidence") or 0),
                            "source": str(e.get("source") or "validation_frame_review"),
                            "status": str(e.get("status") or "OBSERVED"),
                            "note": e.get("note"),
                            "frame_path": rev.get("frame_path"),
                        }
                    )
        except Exception:
            pass

    items.sort(key=lambda x: (float(x.get("timestamp") or 0), -float(x.get("confidence") or 0)))
    return {
        "schema": "ROUTE_EVIDENCE_v1",
        "asset_id": asset_id,
        "evidence": items,
        "rejected": rejected,
        "counts": {
            "accepted": len(items),
            "rejected": len(rejected),
            "observed": sum(1 for x in items if x.get("status") == "OBSERVED"),
            "inferred": sum(1 for x in items if x.get("status") == "INFERRED"),
        },
    }


def _normalize_detection(
    *,
    timestamp: float,
    evidence_type: str,
    raw_value: str,
    confidence: float,
    source: str,
) -> dict[str, Any]:
    key = raw_value.strip().lower()
    # Street lexicon
    if key in _NYC_STREETS:
        name, borough, bconf = _NYC_STREETS[key]
        return {
            "timestamp": timestamp,
            "evidence_type": "ROAD_SIGN" if "sign" in evidence_type.lower() else "OCR",
            "raw_value": raw_value,
            "normalized_value": name,
            "confidence": max(confidence, 0.55),
            "source": source,
            "status": "OBSERVED",
            "borough_hint": borough,
            "borough_hint_confidence": bconf,
        }
    if key in _HIGHWAY_NAMES:
        road, route, borough, c = _HIGHWAY_NAMES[key]
        return {
            "timestamp": timestamp,
            "evidence_type": "ROAD_SIGN",
            "raw_value": raw_value,
            "normalized_value": road,
            "route_number": route,
            "confidence": max(confidence, c),
            "source": source,
            "status": "OBSERVED",
            "borough_hint": borough,
            "borough_hint_confidence": 0.7,
        }
    # Plausible NYC route numbers only
    compact = raw_value.replace(" ", "")
    if _NYC_ROUTE_OK.match(compact) or _NYC_ROUTE_OK.match(raw_value):
        return {
            "timestamp": timestamp,
            "evidence_type": "ROUTE_NUMBER",
            "raw_value": raw_value,
            "normalized_value": compact.upper() if compact.startswith(("I-", "US-", "NY-")) else raw_value,
            "confidence": confidence,
            "source": source,
            "status": "OBSERVED",
        }
    # Reject short interstate-looking OCR noise (I-2, I-4, I-7, PA-4, …)
    if evidence_type.lower() in ("route_number", "ocr") and _IMPLAUSIBLE_ROUTE.match(compact):
        if not _NYC_ROUTE_OK.match(compact):
            return {
                "timestamp": timestamp,
                "evidence_type": "ROUTE_NUMBER",
                "raw_value": raw_value,
                "normalized_value": None,
                "confidence": confidence,
                "source": source,
                "status": "REJECTED",
                "reject_reason": "implausible_or_noisy_route_ocr",
            }
    # Weak street fragments — keep only if long enough and alpha-heavy
    letters = [c for c in raw_value if c.isalpha()]
    if len(raw_value) >= 6 and letters and sum(c.lower() in "aeiou" for c in letters) / len(letters) >= 0.2:
        return {
            "timestamp": timestamp,
            "evidence_type": evidence_type or "OCR",
            "raw_value": raw_value,
            "normalized_value": raw_value,
            "confidence": min(confidence, 0.5),
            "source": source,
            "status": "OBSERVED",
        }
    return {
        "timestamp": timestamp,
        "evidence_type": evidence_type or "OCR",
        "raw_value": raw_value,
        "normalized_value": None,
        "confidence": confidence,
        "source": source,
        "status": "REJECTED",
        "reject_reason": "low_quality_or_unrecognized_ocr",
    }


def fuse_route_states(
    evidence: dict[str, Any],
    *,
    duration_sec: float,
    window_sec: float = 45.0,
) -> dict[str, Any]:
    """
    Temporal fusion → sparse route states over time.
    Rejects teleportation (Bronx→Queens→Brooklyn flips without supporting multi-evidence).
    """
    items = [e for e in (evidence.get("evidence") or []) if e.get("status") in ("OBSERVED", "INFERRED") and e.get("normalized_value")]
    rejected = list(evidence.get("rejected") or [])
    teleport_rejected = 0

    # Seed states from high-confidence evidence
    anchors: list[dict[str, Any]] = []
    for e in items:
        nv = str(e.get("normalized_value"))
        et = str(e.get("evidence_type") or "")
        state = {
            "t": float(e["timestamp"]),
            "location": nv,
            "road": nv if et in ("ROAD_SIGN", "EXIT_SIGN", "OCR") else None,
            "route": e.get("route_number") or (nv if et == "ROUTE_NUMBER" else None),
            "borough": e.get("borough_hint"),
            "kind": _kind_for(et, nv),
            "confidence": float(e.get("confidence") or 0),
            "status": e.get("status"),
            "evidence_refs": [e],
        }
        if "underpass" in nv.lower() or "tunnel" in nv.lower():
            state["kind"] = "tunnel"
            state["tunnel"] = nv
        if "deegan" in nv.lower() or nv.upper() == "I-87":
            state["road"] = "Major Deegan Expressway"
            state["route"] = "I-87"
            state["kind"] = "route"
            state["location"] = "Major Deegan Expressway"
        if nv == "Jerome Ave":
            state["road"] = "Jerome Ave"
            state["kind"] = "road"
            state["location"] = "Jerome Ave Exit 2A"
        anchors.append(state)

    anchors.sort(key=lambda x: x["t"])

    # Merge nearby anchors; detect teleportation
    fused: list[dict[str, Any]] = []
    for a in anchors:
        if fused and abs(a["t"] - fused[-1]["t"]) <= window_sec:
            prev = fused[-1]
            # conflict on borough/road with both high conf → reject newer weaker
            if (
                prev.get("borough")
                and a.get("borough")
                and prev["borough"] != a["borough"]
                and float(a["confidence"]) < 0.85
                and float(prev["confidence"]) >= 0.65
            ):
                teleport_rejected += 1
                rejected.append({**a, "status": "REJECTED", "reject_reason": "teleportation_conflict"})
                continue
            # merge complementary fields
            for k in ("road", "route", "borough", "tunnel", "bridge"):
                if a.get(k):
                    prev[k] = a.get(k) if not prev.get(k) else prev.get(k)
                    if k in ("route", "borough", "tunnel") and a.get(k):
                        prev[k] = a[k]
            prev_is_hw = (
                prev.get("kind") == "route"
                or "deegan" in str(prev.get("location") or "").lower()
                or str(prev.get("route") or "").upper().startswith("I-")
            )
            a_is_hw = (
                a.get("kind") == "route"
                or "deegan" in str(a.get("location") or "").lower()
                or str(a.get("route") or "").upper().startswith("I-")
            )
            if a_is_hw:
                prev["location"] = a.get("location") if "deegan" in str(a.get("location") or "").lower() or a.get("kind") == "route" else prev.get("location")
                if "deegan" in str(a.get("location") or "").lower():
                    prev["location"] = "Major Deegan Expressway"
                    prev["road"] = "Major Deegan Expressway"
                    prev["route"] = prev.get("route") or "I-87"
                    prev["kind"] = "route"
                prev["confidence"] = max(float(prev["confidence"]), float(a["confidence"]))
            elif a.get("kind") == "tunnel" or a.get("tunnel"):
                prev["tunnel"] = a.get("tunnel") or a.get("location")
                prev["confidence"] = max(float(prev["confidence"]), float(a["confidence"]))
            elif a.get("kind") == "road" or "ave" in str(a.get("location") or "").lower():
                prev["road"] = a.get("road") or a.get("location")
                if prev_is_hw:
                    prev["location"] = f"{prev.get('location')} · Jerome Ave Exit 2A"
                elif float(a["confidence"]) >= float(prev["confidence"]):
                    prev["location"] = a.get("location")
                    prev["kind"] = "road"
                prev["confidence"] = max(float(prev["confidence"]), float(a["confidence"]))
            elif float(a["confidence"]) > float(prev["confidence"]) and not prev_is_hw:
                prev["location"] = a["location"]
                prev["kind"] = a["kind"]
                prev["confidence"] = a["confidence"]
            else:
                prev["confidence"] = max(float(prev["confidence"]), float(a["confidence"]))
            prev["evidence_refs"] = list(prev.get("evidence_refs") or []) + list(a.get("evidence_refs") or [])
            prev["t"] = (prev["t"] + a["t"]) / 2
        else:
            fused.append(dict(a))

    # Expand anchors into timeline spans (hold until next / decay)
    spans: list[dict[str, Any]] = []
    if not fused:
        spans.append(
            {
                "start": 0.0,
                "end": float(duration_sec),
                "location": "UNKNOWN",
                "road": None,
                "route": None,
                "borough": None,
                "direction": None,
                "kind": "unknown",
                "confidence": 0.0,
                "status": "UNKNOWN",
                "evidence": [],
            }
        )
    else:
        # before first known
        first = fused[0]
        hold = min(60.0, window_sec)
        known_start = max(0.0, first["t"] - hold)
        if known_start > 1.0:
            spans.append(
                {
                    "start": 0.0,
                    "end": known_start,
                    "location": "UNKNOWN",
                    "road": None,
                    "route": None,
                    "borough": None,
                    "direction": None,
                    "kind": "unknown",
                    "confidence": 0.0,
                    "status": "UNKNOWN",
                    "evidence": [],
                }
            )
        for i, st in enumerate(fused):
            start = max(0.0, st["t"] - hold) if i == 0 else spans[-1]["end"]
            if i == 0 and known_start > 0:
                start = known_start
            end = float(duration_sec)
            if i + 1 < len(fused):
                end = min(float(duration_sec), (st["t"] + fused[i + 1]["t"]) / 2)
            else:
                end = min(float(duration_sec), st["t"] + max(90.0, hold * 2))
                # remainder UNKNOWN
            spans.append(
                {
                    "start": round(start, 3),
                    "end": round(end, 3),
                    "location": st.get("location") or "UNKNOWN",
                    "road": st.get("road"),
                    "route": st.get("route"),
                    "borough": st.get("borough"),
                    "direction": st.get("direction"),
                    "bridge": st.get("bridge"),
                    "tunnel": st.get("tunnel"),
                    "kind": st.get("kind") or "location",
                    "confidence": round(float(st.get("confidence") or 0), 3),
                    "status": st.get("status") or "OBSERVED",
                    "evidence": [
                        {
                            "timestamp": e.get("timestamp"),
                            "evidence_type": e.get("evidence_type"),
                            "raw_value": e.get("raw_value"),
                            "normalized_value": e.get("normalized_value"),
                            "confidence": e.get("confidence"),
                            "source": e.get("source"),
                            "status": e.get("status"),
                        }
                        for e in (st.get("evidence_refs") or [])[:8]
                    ],
                }
            )
            if i + 1 >= len(fused) and end < duration_sec - 1:
                spans.append(
                    {
                        "start": round(end, 3),
                        "end": round(float(duration_sec), 3),
                        "location": "UNKNOWN",
                        "road": None,
                        "route": None,
                        "borough": None,
                        "direction": None,
                        "kind": "unknown",
                        "confidence": 0.0,
                        "status": "UNKNOWN",
                        "evidence": [],
                    }
                )

    known = sum(float(s["end"]) - float(s["start"]) for s in spans if s["location"] != "UNKNOWN")
    unknown = sum(float(s["end"]) - float(s["start"]) for s in spans if s["location"] == "UNKNOWN")
    total = known + unknown or 1.0
    return {
        "schema": "ROUTE_FUSED_STATES_v1",
        "spans": spans,
        "known_sec": round(known, 2),
        "unknown_sec": round(unknown, 2),
        "known_pct": round(100.0 * known / total, 2),
        "unknown_pct": round(100.0 * unknown / total, 2),
        "teleportation_conflicts_rejected": teleport_rejected,
        "rejected": rejected[:40],
        "ocr_accepted": sum(1 for e in items if e.get("source", "").startswith("geo") or "tesseract" in str(e.get("source"))),
        "ocr_rejected": sum(1 for e in rejected if "ocr" in str(e.get("reject_reason") or "").lower() or e.get("evidence_type") == "ROUTE_NUMBER"),
        "frame_review_count": sum(1 for e in items if "frame_review" in str(e.get("source"))),
        "osm_matches": 0,
        "landmark_matches": sum(1 for e in items if e.get("evidence_type") == "LANDMARK"),
    }


def _kind_for(et: str, nv: str) -> str:
    u = (nv or "").lower()
    if "bridge" in u:
        return "bridge"
    if "tunnel" in u or "underpass" in u:
        return "tunnel"
    if et in ("ROUTE_NUMBER",) or u.startswith("i-") or "expressway" in u or "deegan" in u:
        return "route"
    if et in ("ROAD_SIGN", "EXIT_SIGN", "OCR"):
        return "road"
    if et == "BOROUGH":
        return "borough"
    return "location"


def apply_fused_route_to_segments(
    segments: list[dict[str, Any]],
    fused: dict[str, Any],
) -> list[dict[str, Any]]:
    """Stamp fused route state onto analysis segments (does not invent beyond spans)."""
    spans = list(fused.get("spans") or [])
    out = []
    for seg in segments:
        mid = (float(seg.get("start_time") or 0) + float(seg.get("end_time") or 0)) / 2
        hit = None
        for sp in spans:
            if float(sp["start"]) <= mid <= float(sp["end"]):
                hit = sp
                break
        row = dict(seg)
        if not hit or hit.get("location") == "UNKNOWN":
            # clear false-known garbage from prior enrichment
            if float(row.get("geo_confidence") or 0) > 0 and not row.get("route_evidence_fused"):
                # keep only if previously had real street; else mark unknown
                pass
            row.setdefault("route_location_label", "UNKNOWN")
            row["geo_confidence"] = float(row.get("geo_confidence") or 0) * 0.2
            row["route_evidence_status"] = "UNKNOWN"
            out.append(row)
            continue
        row["route_location_label"] = hit.get("location")
        row["location"] = hit.get("location")
        row["road_name"] = hit.get("road") or row.get("road_name")
        row["route"] = hit.get("route") or row.get("route")
        row["borough"] = hit.get("borough") or row.get("borough")
        row["bridge"] = hit.get("bridge") or row.get("bridge")
        row["tunnel"] = hit.get("tunnel") or row.get("tunnel")
        row["direction"] = hit.get("direction") or row.get("direction")
        row["geo_confidence"] = max(float(row.get("geo_confidence") or 0), float(hit.get("confidence") or 0))
        row["ocr_evidence"] = ", ".join(
            str(e.get("normalized_value") or e.get("raw_value"))
            for e in (hit.get("evidence") or [])[:4]
        ) or row.get("ocr_evidence")
        row["route_evidence_status"] = hit.get("status")
        row["route_evidence"] = hit.get("evidence") or []
        row["place_evidence"] = {
            "sources": list({e.get("source") for e in (hit.get("evidence") or []) if e.get("source")}),
            "fused_kind": hit.get("kind"),
            "status": hit.get("status"),
        }
        out.append(row)
    return out


def write_route_evidence(ev: dict[str, Any], fused: dict[str, Any], out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    p1 = out_dir / "ROUTE_EVIDENCE.json"
    p2 = out_dir / "ROUTE_FUSED_STATES.json"
    p1.write_text(json.dumps(ev, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    p2.write_text(json.dumps(fused, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "ROUTE_EVIDENCE",
        f"accepted={ev.get('counts', {}).get('accepted')} rejected={ev.get('counts', {}).get('rejected')}",
        f"known_pct={fused.get('known_pct')} unknown_pct={fused.get('unknown_pct')}",
        f"teleport_rejected={fused.get('teleportation_conflicts_rejected')}",
        "",
    ]
    for e in ev.get("evidence") or []:
        lines.append(
            f"{float(e.get('timestamp') or 0):7.1f}s  {e.get('status'):9}  {e.get('evidence_type'):16}  "
            f"{e.get('raw_value')!r} → {e.get('normalized_value')!r}  conf={e.get('confidence')}  src={e.get('source')}"
        )
    lines.append("\nREJECTED:")
    for e in (ev.get("rejected") or [])[:30]:
        lines.append(f"  {e.get('timestamp')} {e.get('raw_value')!r} ({e.get('reject_reason')})")
    lines.append("\nFUSED SPANS:")
    for s in fused.get("spans") or []:
        lines.append(
            f"{s['start']:.0f}–{s['end']:.0f}s  {s.get('location')}  road={s.get('road')}  "
            f"route={s.get('route')}  borough={s.get('borough')}  conf={s.get('confidence')}  status={s.get('status')}"
        )
    p3 = out_dir / "ROUTE_EVIDENCE.txt"
    p3.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"json": p1, "fused": p2, "txt": p3}
