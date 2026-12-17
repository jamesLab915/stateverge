"""V2.1 validation loop — lineage audit, Top 3, YouTube feedback, next strategy."""

from __future__ import annotations

import json
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.config_loader import load_config
from agents.music_channel import RenderOpts, render_one
from agents.music_label_agent.discovery import discover_candidates
from agents.music_label_agent.evaluation import evaluate_song
from agents.music_label_agent.lineage import (
    aml_output_basename,
    audit_run,
    new_production_lineage_id,
    write_lineage_audit,
)
from agents.music_label_agent.memory import append_strategy, read_jsonl, _append_jsonl
from agents.music_label_agent.paths import CONFIG_PATH, REPORTS_DIR, RUNS_DIR, ensure_dirs, trend_drive_root
from agents.music_label_agent.performance_norm import audience_performance_summary, detect_winner, normalized_performance_score, channel_baseline
from agents.music_label_agent.shorts import build_short_candidates
from agents.music_label_agent.strategist import decide_strategy
from agents.music_label_agent.visual_match import match_visuals
from agents.music_label_agent.youtube_experiment import create_youtube_experiment, import_analytics_file
from agents.music_label_agent.failure_dna import infer_failure_pattern, record_failure_dna
from agents.music_label_agent.maturity import maturity_snapshot
from agents.music_label_agent.orchestrator import _load_channel_cfg, _write_edit_map
from agents.quality_check import verify_render


V21_REPORT_DIR = REPORTS_DIR.parent / "autonomous_music_label_v2_1"


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (s or "x").lower()).strip("_")[:32]


def _load_mvp_top3(run_id: str = "20260819T234640Z") -> list[dict[str, Any]]:
    p = RUNS_DIR / run_id / "run_report.json"
    if not p.is_file():
        p = max(RUNS_DIR.glob("*/run_report.json"), key=lambda x: x.stat().st_mtime, default=None)
    if not p or not p.is_file():
        return []
    rep = json.loads(p.read_text(encoding="utf-8"))
    top3 = (rep.get("phase") or {}).get("evaluation", {}).get("top_3") or []
    strategy = (rep.get("phase") or {}).get("strategy") or {}
    return top3, strategy, rep


def _candidate_for_song(song_id: str, title: str) -> dict[str, Any] | None:
    root = trend_drive_root()
    for base in (root / "cache" / "audio_extend", root / "suno"):
        for d in base.iterdir() if base.is_dir() else []:
            for p in d.glob(f"*{song_id.split('_')[-1]}*_mv300s.mp3"):
                if not p.name.startswith("._"):
                    return {"path": p, "song_id": song_id, "song_title": title}
            for p in d.glob(f"*{song_id.split('_')[-1]}*.mp3"):
                if not p.name.startswith("._") and "_mv300s" not in p.name:
                    return {"path": p, "song_id": song_id, "song_title": title}
    # catalog lookup
    cat = root / "catalog" / "phonk_highway_12.json"
    if cat.is_file():
        data = json.loads(cat.read_text(encoding="utf-8"))
        for tr in data.get("tracks") or []:
            if tr.get("song_title") == title or tr.get("track_id") == song_id:
                ext = root / "cache" / "audio_extend" / "trend_phonk_highway_diff" / f"{tr['track_id']}_mv300s.mp3"
                if ext.is_file():
                    return {**tr, "path": ext}
    return None


def run_validation(*, render_top_n: int = 3, simulated_analytics: bool = True) -> dict[str, Any]:
    """Execute V2.1 acceptance loop."""
    ensure_dirs()
    V21_REPORT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = RUNS_DIR / f"v21_{run_id}"
    run_dir.mkdir(parents=True, exist_ok=True)
    channel_cfg = _load_channel_cfg()

    report: dict[str, Any] = {"run_id": run_id, "version": "v2.1", "phases": {}}

    # 1. Lineage audit on last MVP
    mvp_path = RUNS_DIR / "20260819T234640Z" / "run_report.json"
    if not mvp_path.is_file():
        candidates = sorted(RUNS_DIR.glob("*/run_report.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        mvp_path = candidates[0] if candidates else mvp_path
    audit = audit_run(mvp_path)
    audit_json, audit_md = write_lineage_audit(audit, out_dir=V21_REPORT_DIR)
    report["phases"]["lineage_audit"] = {"verdict": audit.get("verdict"), "json": str(audit_json), "md": str(audit_md), "warnings": audit.get("warnings")}

    top3, mvp_strategy, mvp_rep = _load_mvp_top3()
    if not top3:
        report["status"] = "blocked_no_mvp_top3"
        return report

    strategy = mvp_strategy or decide_strategy()
    report["phases"]["source_strategy"] = strategy.get("strategy_id")

    outputs: list[dict[str, Any]] = []

    # 2. Top 3 hook windows + optional renders
    for rank, sc in enumerate(top3[:3], 1):
        song_id = sc.get("song_id")
        title = sc.get("song_title")
        cand = _candidate_for_song(song_id, title)
        if not cand:
            continue
        audio = Path(cand["path"])
        lineage_id = new_production_lineage_id(
            strategy_id=strategy.get("strategy_id", "unknown"),
            song_id=song_id,
            run_id=run_id,
        )

        shorts = build_short_candidates(audio)
        hook_detail = {"rank": rank, "song_id": song_id, "song_title": title, "shorts": shorts}
        for c in shorts.get("candidates") or []:
            if "start_sec" in c:
                c["hook_end"] = round(c["start_sec"] + c["duration_sec"], 2)
                c["selection_reason"] = f"energy_envelope peak @ {c.get('peak_sec')}s ({c.get('method')})"
                c["audio_features"] = {"method": c.get("method"), "total_sec": c.get("total_sec")}
        (run_dir / f"shorts_{_slug(title)}.json").write_text(json.dumps(hook_detail, indent=2) + "\n", encoding="utf-8")

        visual = match_visuals(song=cand, strategy=strategy, cfg=channel_cfg)
        visual_slug = _slug(strategy.get("visual_strategy", "visual"))
        song_slug = _slug(title)
        out_name = aml_output_basename(
            strategy_id=strategy.get("strategy_id", "strat"),
            song_slug=song_slug,
            visual_slug=visual_slug,
            run_id=run_id,
        )
        out_path = Path(str(channel_cfg["output_dir"])) / out_name

        # Reuse prior AML render for same song+visual if present (avoid duplicate ffmpeg work)
        render_dir = out_path.parent
        existing = sorted(
            render_dir.glob(f"AML_*_{song_slug}_{visual_slug}_*.mp4"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if existing and existing[0].stat().st_size > 50_000_000:
            out_path = existing[0]

        mv_result: dict[str, Any] = {}
        qc: dict[str, Any] = {}
        if rank <= render_top_n:
            if out_path.is_file() and out_path.stat().st_size > 50_000_000:
                mv_result = {
                    "status": "rendered",
                    "output_file": str(out_path),
                    "duration": sc.get("duration_sec") or 388,
                    "skipped_reuse": True,
                }
                qc = verify_render(out_path, target_duration_sec=float(mv_result.get("duration") or 300))
            else:
                try:
                    mv_result = render_one(
                        channel_cfg,
                        music_path=audio,
                        opts=RenderOpts(lyrics="none", use_ai_inspiration=False),
                        allow_repeat=True,
                        output_path=out_path,
                        song_title_override=title,
                        production_lineage_id=lineage_id,
                    )
                    if mv_result.get("status") in ("rendered", "ok") and out_path.is_file():
                        qc = verify_render(out_path, target_duration_sec=float(mv_result.get("duration") or 300))
                except Exception as exc:  # noqa: BLE001
                    mv_result = {"status": "failed", "error": str(exc), "output_file": str(out_path)}
                    record_failure_dna(
                        experiment_id="",
                        production_lineage_id=lineage_id,
                        song_id=song_id,
                        strategy_id=strategy.get("strategy_id", ""),
                        pattern="render_failed",
                        perf={},
                        evidence={"error": str(exc)},
                    )

        edit_subdir = run_dir / _slug(title)
        edit_subdir.mkdir(parents=True, exist_ok=True)
        edit_map = _write_edit_map(
            run_dir=edit_subdir,
            song=cand,
            visual=visual,
            strategy=strategy,
            duration=float(sc.get("duration_sec") or 300),
        )
        edit_map_data = json.loads(edit_map.read_text(encoding="utf-8"))
        edit_map_data["production_lineage_id"] = lineage_id
        edit_map.write_text(json.dumps(edit_map_data, indent=2) + "\n", encoding="utf-8")

        manifest = {
            "production_lineage_id": lineage_id,
            "strategy_id": strategy.get("strategy_id"),
            "song_id": song_id,
            "song_title": title,
            "role": "TOP_CANDIDATE",
            "rank": rank,
            "scorecard": sc,
            "visual_match": visual,
            "edit_map": str(edit_map),
            "render": mv_result,
            "qc": qc,
            "lineage_verdict": "LINEAGE_PASS" if qc.get("ok") else ("LINEAGE_WARNING" if mv_result else "LINEAGE_FAIL"),
        }
        (run_dir / f"lineage_{_slug(title)}.json").write_text(json.dumps(manifest, indent=2, default=str) + "\n", encoding="utf-8")

        _append_jsonl("top_candidates.jsonl", {
            **manifest,
            "composite_score": sc.get("composite_score"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        if mv_result.get("status") in ("rendered", "ok"):
            yt_exp = create_youtube_experiment(
                production_lineage_id=lineage_id,
                song_id=song_id,
                strategy_id=strategy.get("strategy_id"),
                fmt="long",
                duration_sec=float(mv_result.get("duration") or sc.get("duration_sec") or 300),
                title=title,
                output_path=str(out_path),
            )
            manifest["youtube_experiment"] = yt_exp

        outputs.append(manifest)

    report["phases"]["top3_outputs"] = outputs

    # 3. Simulated or real analytics
    analytics_status = "simulated" if simulated_analytics else "live"
    sim_rows = []
    for i, o in enumerate(outputs):
        exp = o.get("youtube_experiment") or {}
        sim_rows.append({
            "experiment_id": exp.get("experiment_id"),
            "production_lineage_id": o.get("production_lineage_id"),
            "strategy_id": strategy.get("strategy_id"),
            "song_id": o.get("song_id"),
            "format": "long",
            "duration_sec": (o.get("render") or {}).get("duration") or 388,
            "measurement_window": "72h",
            "impressions": 1200 + i * 400,
            "views": 180 + i * 45,
            "average_view_duration": 95 + i * 10,
            "average_percentage_viewed": 0.28 + i * 0.04,
            "likes": 8 + i * 2,
            "comments": 1,
            "subscribers_gained": 0 if i == 0 else 1,
            "ctr": 0.06 + i * 0.01,
            "publish_age_hours": 72,
            "simulated": simulated_analytics,
        })

    sim_path = run_dir / "simulated_analytics.json"
    sim_path.write_text(json.dumps(sim_rows, indent=2) + "\n", encoding="utf-8")
    imported = import_analytics_file(sim_path, simulated=simulated_analytics)
    report["phases"]["analytics"] = {"mode": analytics_status, "imported": len(imported), "path": str(sim_path)}

    # 4. Winner detection (no confirmed from simulated)
    detections = []
    baseline = channel_baseline()
    for row in sim_rows:
        perf = normalized_performance_score(row, baseline=baseline)
        det = detect_winner(perf, row=row)
        detections.append(det)
        if det.get("verdict") == "NO_WINNER" and row.get("simulated"):
            record_failure_dna(
                experiment_id=row.get("experiment_id", ""),
                production_lineage_id=row.get("production_lineage_id", ""),
                song_id=row.get("song_id", ""),
                strategy_id=row.get("strategy_id", ""),
                pattern=infer_failure_pattern(perf=perf, row=row),
                perf=perf,
                evidence={"simulated": True},
            )
    report["phases"]["winner_detection"] = detections

    # 5. Next strategy (with audience feedback inputs)
    next_strategy = decide_strategy(seed=int(time.time()) % 100000)
    append_strategy(next_strategy)
    report["phases"]["next_strategy"] = next_strategy
    report["phases"]["maturity"] = maturity_snapshot()
    report["phases"]["audience_summary"] = audience_performance_summary()

    report["status"] = "complete"
    report["elapsed_sec"] = round(time.time() - t0, 1)
    report["legacy_leakage_fixed"] = {
        "discovery": "agents/music_label_agent/discovery.py (strategy-driven, not phonk-hardcoded)",
        "naming": "AML_<strategy>_<song>_<visual>_<run>.mp4",
        "terminology": "TOP_CANDIDATE vs CONFIRMED_WINNER separation",
    }

    out = V21_REPORT_DIR / f"V21_VALIDATION_{run_id}.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    _write_v21_md(report, audit)
    report["report_path"] = str(out)

    from agents.music_label_agent.orchestrator import _write_dashboard

    _write_dashboard(
        {
            "lineage_status": audit.get("verdict"),
            "status": report.get("status"),
            "phase": {
                "top_candidate": (top3[0] if top3 else {}),
                "learning": {"next_recommendation": next_strategy.get("reasoning_summary")},
            },
        },
        strategy,
    )
    return report


def _write_v21_md(report: dict[str, Any], audit: dict[str, Any]) -> Path:
    p = V21_REPORT_DIR / "V2_1_VALIDATION_REPORT.md"
    phases = report.get("phases") or {}
    lines = [
        "# V2.1 Validation Report",
        "",
        f"**Run:** {report.get('run_id')}",
        f"**Status:** {report.get('status')}",
        f"**Elapsed:** {report.get('elapsed_sec')}s",
        "",
        "## 1. Lineage Audit (MVP)",
        f"- Verdict: **{audit.get('verdict')}**",
        f"- Top candidate: {audit.get('top_candidate', {}).get('song_title')} (score {audit.get('top_candidate', {}).get('composite_score')})",
        f"- Render: `{audit.get('render_output')}`",
    ]
    for w in audit.get("warnings") or []:
        lines.append(f"- Warning: {w}")
    for f in audit.get("failures") or []:
        lines.append(f"- Failure: {f}")

    lines.extend(["", "## 2. Legacy Leakage", ""])
    leg = report.get("legacy_leakage_fixed") or {}
    for k, v in leg.items():
        lines.append(f"- **{k}:** {v}")
    lines.append("- Active production path now uses `discovery.discover_candidates()` (strategy-driven)")
    lines.append("- Render naming uses `AML_<strategy>_<song>_<visual>_<run>.mp4`")
    lines.append("- TOP_CANDIDATE ≠ CONFIRMED_WINNER until real YouTube performance")

    mat = phases.get("maturity") or {}
    lines.extend([
        "",
        "## 3. Strategy Maturity",
        f"- State: **{mat.get('state')}** ({mat.get('valid_experiments')} valid experiments)",
        f"- Experiment mix: {mat.get('experiment_mix')}",
        f"- Signal weights: {mat.get('signal_weights')}",
    ])

    lines.extend(["", "## 4. Top 3 Outputs", ""])
    for o in phases.get("top3_outputs") or []:
        lines.append(f"### #{o.get('rank')} {o.get('song_title')} — TOP_CANDIDATE")
        lines.append(f"- lineage: `{o.get('production_lineage_id')}`")
        r = o.get("render") or {}
        if r.get("output_file"):
            lines.append(f"- MV: `{r.get('output_file')}` QC={o.get('qc', {}).get('ok')}")
        exp = o.get("youtube_experiment") or {}
        if exp.get("experiment_id"):
            lines.append(f"- YouTube experiment: `{exp.get('experiment_id')}`")

    analytics = phases.get("analytics") or {}
    lines.extend([
        "",
        "## 5. YouTube Experiment Setup",
        f"- Analytics mode: **{analytics.get('mode')}** (imported {analytics.get('imported')} rows)",
        f"- Simulated path: `{analytics.get('path')}`" if analytics.get("mode") == "simulated" else "",
    ])

    lines.extend(["", "## 6. Winner Detection", ""])
    for d in phases.get("winner_detection") or []:
        lines.append(f"- **{d.get('verdict')}:** {d.get('reason')}")

    aud = phases.get("audience_summary") or {}
    lines.extend([
        "",
        "## 7. Analytics Integration",
        "- Existing adapter: `stateverge.autonomous.youtube_analytics` (via `youtube-feedback` CLI)",
        "- Fallback: `import-youtube <csv|json>` manual import",
        f"- Snapshots in memory: {aud.get('snapshot_count')}",
        f"- Confirmed winners: {aud.get('confirmed_winners')} (simulated runs do NOT populate)",
    ])

    ns = phases.get("next_strategy") or {}
    lines.extend([
        "",
        "## 8. Next Strategy",
        f"- Type: **{ns.get('experiment_type')}**",
        f"- Genre: {ns.get('genre')} / {ns.get('subgenre')}",
        f"- Visual: {ns.get('visual_strategy')}",
        f"- Maturity: {ns.get('strategy_maturity')}",
        f"- Reasoning: {ns.get('reasoning_summary')}",
        "",
        "## 9. Known Limitations",
        "- Historical audio still in `trend_phonk_highway_diff/` folder until new Suno batches land",
        "- Simulated analytics cannot confirm winners",
        "- YouTube Analytics API may require manual import until OAuth scopes enabled",
        "- Full MV render is compute-heavy; shorts hook windows are metadata-only in this loop",
        "",
        "## 10. Files Changed (V2.1 additive)",
        "- `agents/music_label_agent/lineage.py` — PRODUCTION_LINEAGE_ID + LINEAGE_AUDIT",
        "- `agents/music_label_agent/discovery.py` — strategy-driven discovery (flags legacy folder mismatch)",
        "- `agents/music_label_agent/maturity.py` — COLD_START / LEARNING / MATURE + experiment mix",
        "- `agents/music_label_agent/performance_norm.py` — normalized score + winner detector",
        "- `agents/music_label_agent/youtube_experiment.py` — experiment manifest + manual import",
        "- `agents/music_label_agent/validate_v21.py` — full acceptance loop",
        "- `agents/music_label_agent/strategist.py` — audience feedback + DATA OVERRIDE",
        "- `agents/music_label_agent/orchestrator.py` — AML naming, TOP_CANDIDATE memory",
        "- `agents/registry.py` — `production_lineage_id` on render records",
        "- `config/music_label_agent.yaml` — maturity thresholds, performance weights",
        "- `scripts/music_label_agent.py` — validate-v21, import-youtube, youtube-feedback",
    ])
    p.write_text("\n".join(l for l in lines if l is not None) + "\n", encoding="utf-8")
    return p
