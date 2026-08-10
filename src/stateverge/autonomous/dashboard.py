"""Operator dashboard artifacts (JSON + HTML) for Control Center / CLI."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from stateverge.autonomous.experiments import active_experiments_summary
from stateverge.autonomous.health import collect_health
from stateverge.autonomous.performance import learning_report
from stateverge.autonomous.strategy_memory import StrategyMemory


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_dashboard(
    *,
    status: dict[str, Any],
    cfg: dict[str, Any],
    root: Path,
    memory: StrategyMemory,
) -> dict[str, Any]:
    health = collect_health(cfg, root=root)
    report = learning_report(root / "data" / "edit_agent" / "outcomes.jsonl")
    counts = status.get("asset_counts") or {}
    attention = list(health.get("attention") or [])
    # surface NEEDS_ATTENTION / ERROR counts
    for k in ("NEEDS_ATTENTION", "ERROR", "QC_FAILED"):
        if counts.get(k):
            attention.append(f"{k}:{counts[k]}")

    obs: list[str] = list(report.get("observations") or [])
    if memory.observations_path.is_file():
        lines = memory.observations_path.read_text(encoding="utf-8").strip().splitlines()
        for line in lines[-5:]:
            try:
                obs.append(json.loads(line).get("text") or "")
            except json.JSONDecodeError:
                pass

    geo_block: dict[str, Any] = {"available": False}
    try:
        from stateverge.geo.scan import health as geo_health

        gh = geo_health()
        by = (gh.get("counts") or {}).get("by_geo_status") or {}
        geo_block = {
            "available": True,
            "total": (gh.get("counts") or {}).get("total"),
            "confirmed": by.get("CONFIRMED", 0),
            "likely": by.get("LIKELY", 0),
            "uncertain": by.get("UNCERTAIN", 0),
            "unknown": by.get("UNKNOWN", 0),
            "failed": by.get("FAILED", 0),
            "regions": gh.get("regions"),
        }
        try:
            from stateverge.geo.db import GeoDB

            gdb = GeoDB(root / "data" / "geo" / "db" / "geo_index.sqlite")
            geo_block["top_highways"] = gdb.top_tags("highway", limit=8)
            geo_block["top_bridges"] = gdb.top_tags("bridge", limit=8)
            geo_block["top_tunnels"] = gdb.top_tags("tunnel", limit=8)
            geo_block["boroughs"] = gdb.top_tags("borough", limit=8)
        except Exception:
            pass
    except Exception as exc:
        geo_block = {"available": False, "error": repr(exc)}

    dash = {
        "version": "autonomous_dashboard_v1",
        "updated_at": _utc(),
        "system": health.get("system"),
        "mode": status.get("mode"),
        "today": {
            "discovered": counts.get("DISCOVERED", 0),
            "analyzed": counts.get("ANALYZED", 0) + counts.get("VALUE_SCORED", 0),
            "selected": counts.get("SELECTED", 0),
            "editing": counts.get("EDITING", 0) + counts.get("EDIT_PLANNED", 0),
            "rendered": counts.get("RENDERED", 0),
            "qc_passed": counts.get("QC_PASSED", 0),
            "metadata_ready": counts.get("METADATA_READY", 0),
            "uploaded": counts.get("UPLOADED", 0) + counts.get("PUBLISHED", 0),
            "rejected": counts.get("REJECTED", 0),
        },
        "geo": geo_block,
        "queue_next": _infer_next(counts),
        "performance": {
            "outcomes": report.get("n_outcomes"),
            "labels": report.get("labels"),
            "cohorts": report.get("cohorts"),
            "learning_level": report.get("level"),
        },
        "agent_learned": [o for o in obs if o][-8:],
        "experiments": active_experiments_summary(memory, limit=10),
        "strategy_version": status.get("strategy_version"),
        "strategy_confidence": status.get("strategy_confidence"),
        "flags": status.get("flags"),
        "attention": attention,
        "health": health,
        "last_run": status.get("last_run"),
    }
    return dash


def _infer_next(counts: dict[str, int]) -> str:
    order = [
        ("DISCOVERED", "analyze"),
        ("ANALYZED", "decide"),
        ("VALUE_SCORED", "decide"),
        ("SELECTED", "plan"),
        ("EDIT_PLANNED", "render"),
        ("RENDERED", "qc"),
        ("QC_PASSED", "metadata"),
        ("METADATA_READY", "upload_or_wait"),
        ("ANALYTICS_PENDING", "learn"),
    ]
    for st, action in order:
        if counts.get(st, 0) > 0:
            return f"{action} ({st}×{counts[st]})"
    return "idle_watch_inbox"


def write_dashboard_artifacts(dash: dict[str, Any], *, root: Path) -> dict[str, str]:
    out_dir = root / "data" / "autonomous"
    out_dir.mkdir(parents=True, exist_ok=True)
    jpath = out_dir / "dashboard.json"
    hpath = out_dir / "dashboard.html"
    jpath.write_text(json.dumps(dash, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    sys_color = {"ONLINE": "#15803d", "DEGRADED": "#b45309", "STOPPED": "#b91c1c"}.get(
        str(dash.get("system")), "#52525b"
    )
    today = dash.get("today") or {}
    flags = dash.get("flags") or {}
    attn = dash.get("attention") or []
    learned = dash.get("agent_learned") or []
    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<title>StateVerge Autonomous</title>
<meta http-equiv="refresh" content="60"/>
<style>
body{{font-family:ui-sans-serif,system-ui;background:#fafafa;color:#18181b;margin:0;padding:2rem}}
h1{{font-size:1.5rem;margin:0 0 .25rem}}
.sub{{color:#71717a;margin-bottom:1.5rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:.75rem;margin:1rem 0}}
.card{{background:#fff;border:1px solid #e4e4e7;border-radius:8px;padding:1rem}}
.badge{{display:inline-block;padding:.2rem .6rem;border-radius:999px;color:#fff;background:{sys_color};font-size:.85rem}}
ul{{padding-left:1.2rem}} li{{margin:.25rem 0}}
code{{background:#f4f4f5;padding:.1rem .3rem;border-radius:4px}}
</style></head><body>
<h1>StateVerge Autonomous OS</h1>
<div class="sub">NYC Driving · mode <code>{dash.get("mode")}</code> · {dash.get("updated_at")}</div>
<p><span class="badge">{dash.get("system")}</span>
 &nbsp; next: <strong>{dash.get("queue_next")}</strong>
 &nbsp; strategy: <code>{dash.get("strategy_version")}</code></p>
<div class="grid">
{''.join(f'<div class="card"><div style="color:#71717a;font-size:.75rem">{k}</div><div style="font-size:1.4rem;font-weight:600">{v}</div></div>' for k,v in today.items())}
</div>
<div class="card"><h3>Geo Intelligence</h3><pre>{json.dumps(dash.get("geo") or {{}}, indent=2)}</pre></div>
<div class="card"><h3>Flags</h3><pre>{json.dumps(flags, indent=2)}</pre></div>
<div class="card"><h3>Attention</h3><ul>{''.join(f'<li>{a}</li>' for a in attn) or '<li>none</li>'}</ul></div>
<div class="card"><h3>Agent learned</h3><ul>{''.join(f'<li>{a}</li>' for a in learned[-6:]) or '<li>cold start</li>'}</ul></div>
</body></html>
"""
    hpath.write_text(html, encoding="utf-8")

    # Mirror for Control Center logs
    cc = Path.home() / "StateVerge_Control_Center" / "logs"
    paths = {"dashboard_json": str(jpath), "dashboard_html": str(hpath)}
    try:
        cc.mkdir(parents=True, exist_ok=True)
        (cc / "autonomous_os_status.json").write_text(
            json.dumps(dash, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        paths["control_center"] = str(cc / "autonomous_os_status.json")
    except OSError:
        pass
    return paths
