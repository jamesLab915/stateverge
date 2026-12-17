"""EDIT_MAP.html — edit decisions + ROUTE TIMELINE for human review."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any


def _color(decision: str, highlight: bool) -> str:
    if highlight:
        return "#7c3aed"
    d = str(decision or "KEEP").upper()
    return {
        "KEEP": "#16a34a",
        "REMOVE": "#dc2626",
        "SHORTEN": "#ca8a04",
        "PROTECTED": "#2563eb",
    }.get(d, "#6b7280")


def write_edit_map(
    *,
    asset_id: str,
    source: str,
    segments: list[dict[str, Any]],
    cold_open: dict[str, Any] | None,
    out_path: Path,
    original_duration: float,
    route_summary: dict[str, Any] | None = None,
    route_timeline: dict[str, Any] | None = None,
    route_events: list[dict[str, Any]] | None = None,
    story_arc: dict[str, Any] | None = None,
    edit_blocks: list[dict[str, Any]] | None = None,
    continuity_windows: list[dict[str, Any]] | None = None,
    route_fused: dict[str, Any] | None = None,
    route_mode: str | None = None,
) -> Path:
    total = max(original_duration, 1.0)
    bars = []
    for s in segments:
        a = float(s.get("start_time") or 0)
        b = float(s.get("end_time") or a)
        left = 100.0 * a / total
        width = max(0.05, 100.0 * (b - a) / total)
        payload = {
            "segment_id": s.get("segment_id"),
            "start": a,
            "end": b,
            "duration": round(b - a, 2),
            "decision": s.get("decision"),
            "edit_score": s.get("edit_score"),
            "geo_story_value": s.get("geo_story_value"),
            "geo_story_reason": s.get("geo_story_reason"),
            "story_phase": s.get("story_phase"),
            "keep_for_continuity": bool(s.get("keep_for_continuity")),
            "continuity_protected": bool(s.get("continuity_protected")),
            "interest": s.get("interest_score"),
            "continuity": s.get("continuity_score"),
            "visual": s.get("visual_quality") or s.get("visual_score"),
            "technical": s.get("technical_score"),
            "reasons": s.get("reasons") or [],
            "scene_type": s.get("scene_type"),
            "borough": s.get("borough"),
            "route": s.get("route"),
            "road_name": s.get("road_name"),
            "location": s.get("route_location_label") or s.get("location"),
            "direction": s.get("direction"),
            "landmarks": s.get("landmarks"),
            "bridge": s.get("bridge"),
            "tunnel": s.get("tunnel"),
            "geo_confidence": s.get("geo_confidence"),
            "nearby_route_events": s.get("nearby_route_events") or [],
            "highlight": bool(s.get("is_highlight")),
            "route_evidence": s.get("route_evidence") or [],
            "route_evidence_status": s.get("route_evidence_status"),
            "continuity_window": s.get("continuity_window"),
        }
        color = _color(str(s.get("decision")), bool(s.get("is_highlight")))
        outline = "outline:1px solid #38bdf8;" if s.get("keep_for_continuity") else ""
        bars.append(
            f'<div class="seg" style="left:{left:.3f}%;width:{width:.3f}%;background:{color};{outline}" '
            f'data-json="{html.escape(json.dumps(payload), quote=True)}"></div>'
        )

    co_html = ""
    if cold_open:
        ca = float(cold_open.get("start_time") or cold_open.get("timestamp") or 0)
        cb = float(cold_open.get("end_time") or ca + float(cold_open.get("duration") or 5))
        left = 100.0 * ca / total
        width = max(0.2, 100.0 * (cb - ca) / total)
        co_html = f'<div class="cold" style="left:{left:.3f}%;width:{width:.3f}%"></div>'

    # Route timeline track
    rt_bars = []
    for e in (route_timeline or {}).get("entries") or []:
        a, b = float(e["start"]), float(e["end"])
        left = 100.0 * a / total
        width = max(0.05, 100.0 * (b - a) / total)
        known = e.get("location") != "UNKNOWN"
        col = "#0ea5e9" if known else "#334155"
        rt_bars.append(
            f'<div class="rt" style="left:{left:.3f}%;width:{width:.3f}%;background:{col}" '
            f'title="{html.escape(str(e.get("location")))} conf={e.get("confidence")}"></div>'
        )

    # Story arc strip
    sa_bars = []
    phase_colors = {
        "ORIGIN": "#a78bfa", "TRAVEL": "#64748b", "APPROACH": "#f59e0b",
        "TRANSITION": "#3b82f6", "HIGHLIGHT": "#ec4899", "DEPARTURE": "#14b8a6",
        "DESTINATION": "#22c55e",
    }
    for p in (story_arc or {}).get("phases") or []:
        a, b = float(p["start"]), float(p["end"])
        left = 100.0 * a / total
        width = max(0.05, 100.0 * (b - a) / total)
        col = phase_colors.get(str(p.get("phase")), "#475569")
        sa_bars.append(
            f'<div class="sa" style="left:{left:.3f}%;width:{width:.3f}%;background:{col}" '
            f'title="{html.escape(str(p.get("phase")))}: {html.escape(str(p.get("note") or ""))}"></div>'
        )

    # FINAL EDIT BLOCK TIMELINE
    blk_bars = []
    for b in edit_blocks or []:
        a, b_end = float(b["start"]), float(b["end"])
        left = 100.0 * a / total
        width = max(0.08, 100.0 * (b_end - a) / total)
        action = str(b.get("recommended_action") or "KEEP")
        color = _color(action, False)
        if b.get("keep_for_continuity") or b.get("event_window_protected"):
            color = "#2563eb"
        risk = b.get("cut_risk") or b.get("cut_risk_exit") or []
        outline = "outline:2px solid #f97316;" if risk else ""
        payload = {
            "block_id": b.get("block_id"),
            "start": a,
            "end": b_end,
            "duration": b.get("duration"),
            "action": action,
            "story_role": b.get("story_role"),
            "road": b.get("road"),
            "location": b.get("location"),
            "avg_score": b.get("average_edit_score"),
            "segment_count": b.get("segment_count"),
            "cut_risk": risk,
            "event_window_protected": bool(b.get("event_window_protected")),
            "natural_cut": b.get("natural_cut") or b.get("natural_cut_exit"),
        }
        blk_bars.append(
            f'<div class="blk" style="left:{left:.3f}%;width:{width:.3f}%;background:{color};{outline}" '
            f'data-json="{html.escape(json.dumps(payload), quote=True)}"></div>'
        )

    # Continuity windows strip
    cw_bars = []
    for w in continuity_windows or []:
        a, b = float(w["window_start"]), float(w["window_end"])
        left = 100.0 * a / total
        width = max(0.08, 100.0 * (b - a) / total)
        cw_bars.append(
            f'<div class="cw" style="left:{left:.3f}%;width:{width:.3f}%;background:#38bdf8" '
            f'title="{html.escape(str(w.get("protected_event")))}: {html.escape(str(w.get("reason") or ""))}"></div>'
        )

    # Events list
    ev_rows = []
    for e in (route_events or [])[:80]:
        ev_items = e.get("evidence_items") or []
        ev_txt = e.get("evidence") or ", ".join(
            str(x.get("normalized_value") or x.get("raw_value") or x.get("note") or "") for x in ev_items[:3]
        )
        ev_rows.append(
            f"<tr><td>{e.get('timestamp'):.1f}s</td><td><code>{html.escape(str(e.get('event_type')))}</code></td>"
            f"<td>{html.escape(str(e.get('location')))}</td>"
            f"<td>{html.escape(str(e.get('road') or '-'))}</td>"
            f"<td>{e.get('confidence')}</td>"
            f"<td>{html.escape(str(ev_txt or ''))}</td></tr>"
        )

    rs = route_summary or {}
    unknown_pct = (route_timeline or {}).get("unknown_pct", (route_fused or {}).get("unknown_pct", "?"))
    known_pct = (route_timeline or {}).get("known_pct", (route_fused or {}).get("known_pct", "?"))
    from_to = f"{(story_arc or {}).get('from')} → {(story_arc or {}).get('to')}"
    n_blocks = len(edit_blocks or [])
    mode = route_mode or "-"

    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<title>EDIT_MAP V3 {html.escape(asset_id)}</title>
<style>
body{{font-family:ui-sans-serif,system-ui,sans-serif;margin:24px;background:#0b0f14;color:#e5e7eb}}
h1{{font-size:18px;margin:0 0 6px}} h2{{font-size:14px;margin:18px 0 8px;color:#93c5fd}}
.meta{{color:#9ca3af;font-size:13px;margin-bottom:10px;word-break:break-all}}
.box{{background:#0f172a;border:1px solid #1e293b;border-radius:8px;padding:10px 12px;margin-bottom:12px;font-size:13px}}
.legend span{{display:inline-block;margin-right:10px;font-size:12px}}
.sw{{display:inline-block;width:11px;height:11px;border-radius:2px;margin-right:4px;vertical-align:middle}}
.track{{position:relative;height:44px;background:#111827;border:1px solid #1f2937;border-radius:6px;overflow:hidden;margin-bottom:8px}}
.track.lg{{height:56px}}
.track.sm{{height:22px}}
.seg,.blk,.rt,.sa,.cw,.cold{{position:absolute;top:0;bottom:0;opacity:.92;cursor:pointer}}
.cold{{top:-5px;height:5px;background:#c026d3}}
.seg:hover,.blk:hover{{outline:2px solid #fff;z-index:2}}
#panel{{margin-top:12px;padding:12px;background:#111827;border:1px solid #1f2937;border-radius:8px;min-height:150px;font-size:13px}}
table{{width:100%;border-collapse:collapse;font-size:12px}} td,th{{border-bottom:1px solid #1f2937;padding:4px 6px;text-align:left}}
code{{color:#93c5fd}} .note{{color:#94a3b8;font-size:12px}}
</style></head><body>
<h1>Editor V2 EDIT_MAP V3 — {html.escape(asset_id)} · mode {html.escape(str(mode))}</h1>
<div class="meta">source: {html.escape(source)}<br/>duration: {original_duration:.1f}s · analysis segments: {len(segments)} · edit blocks: {n_blocks} · story: {html.escape(from_to)}</div>
<div class="box">
  <div><b>Principle</b>: 5s = analysis · EDIT_BLOCK = cut unit · GEO = route/story/continuity (not fame→KEEP)</div>
  <div><b>Known geo</b>: {known_pct}% · <b>UNKNOWN</b>: {unknown_pct}% · detections={(rs.get('detection_count') if rs else 0)} · sources={html.escape(', '.join(str(x) for x in (rs.get('geo_sources') or [])[:8]) or 'none')}</div>
  <div><b>Continuity windows</b>: {len(continuity_windows or [])} · OBSERVED/INFERRED/UNKNOWN labeled in panel evidence</div>
</div>
<div class="legend">
  <span><i class="sw" style="background:#16a34a"></i>KEEP</span>
  <span><i class="sw" style="background:#dc2626"></i>REMOVE</span>
  <span><i class="sw" style="background:#ca8a04"></i>SHORTEN</span>
  <span><i class="sw" style="background:#2563eb"></i>PROTECTED / EVENT_WINDOW</span>
  <span><i class="sw" style="background:#0ea5e9"></i>Known route</span>
  <span><i class="sw" style="background:#334155"></i>UNKNOWN</span>
  <span><i class="sw" style="background:#38bdf8"></i>Continuity window</span>
</div>
<h2>1) ANALYSIS SEGMENTS</h2>
<div class="track">{co_html}{''.join(bars)}</div>
<div class="note">{len(segments)} analysis segments</div>
<h2>2) EDIT BLOCKS</h2>
<div class="track lg">{''.join(blk_bars) or '<div class="note" style="padding:8px">No edit blocks (mode A)</div>'}</div>
<div class="note">{n_blocks} final edit blocks</div>
<h2>3) ROUTE / STORY</h2>
<div class="track sm">{''.join(rt_bars)}</div>
<div class="note">ROUTE_TIMELINE · cyan=known · slate=UNKNOWN</div>
<div class="track sm">{''.join(sa_bars)}</div>
<div class="note">STORY_ARC</div>
<div class="track sm">{''.join(cw_bars)}</div>
<div class="note">CONTINUITY WINDOWS</div>
<div id="panel">Click a segment/block. Ask: why Brooklyn Bridge / approach / keep / cut — and which evidence (OCR, frame review, OSM, inference)?</div>
<h2>4) Route events</h2>
<table><thead><tr><th>t</th><th>event</th><th>location</th><th>road</th><th>conf</th><th>evidence</th></tr></thead>
<tbody>{''.join(ev_rows) or '<tr><td colspan=6>No structured events</td></tr>'}</tbody></table>
<script>
const panel=document.getElementById('panel');
document.querySelectorAll('.seg').forEach(el=>{{
  el.addEventListener('click',()=>{{
    const d=JSON.parse(el.dataset.json);
    const ev=(d.route_evidence||[]).map(e=>`${{e.status||''}} ${{e.evidence_type||''}} ${{e.raw_value||''}}→${{e.normalized_value||''}} (${{e.source||''}})`).join('<br/>')||'-';
    const cw=d.continuity_window?`window ${{d.continuity_window.window_id}} event=${{d.continuity_window.protected_event}} ${{d.continuity_window.window_start}}–${{d.continuity_window.window_end}} · ${{d.continuity_window.reason||''}}`:'none';
    panel.innerHTML=`
      <div><b>SEGMENT ${{d.segment_id}}</b> · <code>${{d.decision}}</code>
        ${{d.keep_for_continuity?' · <b>KEEP_FOR_CONTINUITY</b>':''}}
        · ${{d.start.toFixed(1)}}–${{d.end.toFixed(1)}}s · block/ev_status=${{d.route_evidence_status||'-'}}</div>
      <div>EDIT_SCORE=${{d.edit_score}} · GEO_STORY_VALUE=${{d.geo_story_value}} · phase=${{d.story_phase||'-'}}</div>
      <div>location=${{d.location||'UNKNOWN'}} · road=${{d.road_name||d.route||'-'}} · dir=${{d.direction||'-'}} · borough=${{d.borough||'-'}} · geo_conf=${{d.geo_confidence||0}}</div>
      <div><b>evidence</b><br/>${{ev}}</div>
      <div><b>continuity</b>: ${{cw}}</div>
      <div>reasons: ${{(d.reasons||[]).join(' · ')||'-'}}</div>`;
  }});
}});
document.querySelectorAll('.blk').forEach(el=>{{
  el.addEventListener('click',()=>{{
    const d=JSON.parse(el.dataset.json);
    panel.innerHTML=`
      <div><b>EDIT_BLOCK ${{d.block_id}}</b> · <code>${{d.action}}</code>
        ${{d.event_window_protected?' · <b>EVENT_WINDOW</b>':''}}
        · ${{d.start.toFixed(1)}}–${{d.end.toFixed(1)}}s (${{d.duration}}s)</div>
      <div>story=${{d.story_role||'-'}} · road=${{d.road||'-'}} · location=${{d.location||'UNKNOWN'}}</div>
      <div>avg_score=${{d.avg_score}} · analysis_segments=${{d.segment_count}} · natural_cut=${{d.natural_cut||'-'}}</div>
      <div>cut_risk: ${{(d.cut_risk||[]).join(' · ')||'none'}}</div>`;
  }});
}});
</script>
</body></html>
"""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(page, encoding="utf-8")
    return out_path
