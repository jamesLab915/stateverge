"""Autonomous Music Label V2 orchestrator — one full MVP loop."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.config_loader import CODE_ROOT, load_config
from agents.music_channel import RenderOpts, render_one
from agents.music_label_agent.budget import can_spend, load_budget_state, record_spend
from agents.music_label_agent.evaluation import evaluate_song, rank_candidates
from agents.music_label_agent.learning import build_learning
from agents.music_label_agent.memory import (
    append_experiment,
    append_failure,
    append_learning,
    append_song,
    append_strategy,
    memory_summary,
    read_jsonl,
    _append_jsonl,
)
from agents.music_label_agent.maturity import maturity_snapshot
from agents.music_label_agent.paths import CONFIG_PATH, DASHBOARD_JSON, REPORTS_DIR, RUNS_DIR, ensure_dirs
from agents.music_label_agent.discovery import discover_candidates
from agents.music_label_agent.lineage import aml_output_basename, new_production_lineage_id
from agents.music_label_agent.shorts import build_short_candidates
from agents.music_label_agent.strategist import decide_strategy
from agents.music_label_agent.visual_match import match_visuals
from agents.music_label_agent.winner_dna import extract_winner_dna
from agents.quality_check import verify_render


def _load_channel_cfg() -> dict[str, Any]:
    ml = load_config(CONFIG_PATH)
    rel = ml.get("channels", {}).get("config_path") or "config/trend_drive_mv_channel.yaml"
    return load_config(CODE_ROOT / rel)


def _discover_candidates(strategy: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    return discover_candidates(strategy)


def _write_edit_map(
    *,
    run_dir: Path,
    song: dict[str, Any],
    visual: dict[str, Any],
    strategy: dict[str, Any],
    duration: float,
) -> Path:
    """Minimal EDIT MAP JSON for MVP (Editor V2 HTML optional)."""
    segments = []
    t = 0.0
    for i, mat in enumerate(visual.get("selected_materials") or []):
        seg_dur = min(float(mat.get("duration") or 120), max(30.0, duration / max(1, len(visual.get("selected_materials") or [1]))))
        segments.append(
            {
                "segment_id": f"seg_{i+1:03d}",
                "start_time": t,
                "end_time": min(duration, t + seg_dur),
                "decision": "KEEP",
                "source": mat.get("path"),
                "match_score": mat.get("match_score"),
                "story_phase": ["open", "build", "sustain", "close"][min(i, 3)],
            }
        )
        t += seg_dur
        if t >= duration:
            break

    doc = {
        "version": "music_label_edit_map_v1",
        "song_id": song.get("song_id"),
        "song_title": song.get("song_title"),
        "strategy_id": strategy.get("strategy_id"),
        "visual_strategy": visual.get("visual_strategy"),
        "visual_arc": visual.get("visual_arc"),
        "cut_density_target": visual.get("cut_density_target"),
        "transition_strategy": visual.get("transition_strategy"),
        "duration_sec": duration,
        "segments": segments,
    }
    out = run_dir / "EDIT_MAP.json"
    out.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def run_once(*, seed: int | None = None, skip_render: bool = False) -> dict[str, Any]:
    """Execute one OBSERVE→LEARN cycle; returns run report."""
    t0 = time.time()
    ensure_dirs()
    ml_cfg = load_config(CONFIG_PATH)
    channel_cfg = _load_channel_cfg()
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    report: dict[str, Any] = {
        "run_id": run_id,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "phase": {},
        "status": "running",
    }

    # OBSERVE + STRATEGY
    strategy = decide_strategy(seed=seed)
    append_strategy(strategy)
    report["phase"]["strategy"] = strategy

    ok, reason = can_spend(candidates=strategy.get("candidate_count", 3), renders=0 if skip_render else 1)
    if not ok:
        report["status"] = "blocked_budget"
        report["blocked_reason"] = reason
        _write_dashboard(report, strategy)
        return report

    # GENERATE (reuse existing candidates — Suno optional)
    candidates, gen_meta = _discover_candidates(strategy)
    record_spend(candidates=len(candidates))
    report["phase"]["generate"] = gen_meta

    if len(candidates) < int((ml_cfg.get("evaluation") or {}).get("min_candidates") or 3):
        report["status"] = "blocked_insufficient_candidates"
        append_failure({"run_id": run_id, "reason": "insufficient_candidates", "meta": gen_meta})
        _write_dashboard(report, strategy)
        return report

    # EVALUATE
    scorecards: list[dict[str, Any]] = []
    for c in candidates:
        sc = evaluate_song(
            Path(c["path"]),
            strategy=strategy,
            catalog_meta=c,
            song_id=c["song_id"],
        )
        sc["song_title"] = c.get("song_title")
        scorecards.append(sc)
        append_song({**sc, "run_id": run_id})

    passed, rejected = rank_candidates(
        scorecards,
        min_score=float((ml_cfg.get("evaluation") or {}).get("min_score_to_render") or 0.55),
    )
    report["phase"]["evaluation"] = {
        "scorecards": scorecards,
        "passed_count": len(passed),
        "rejected_count": len(rejected),
        "top_3": passed[:3],
    }

    for r in rejected:
        append_failure({"run_id": run_id, "song_id": r.get("song_id"), "reject_reasons": r.get("reject_reasons")})

    if not passed:
        report["status"] = "all_rejected"
        learning = build_learning(
            strategy=strategy,
            scorecards=scorecards,
            winner=None,
            rejected=rejected,
            experiment_meta=gen_meta,
        )
        append_learning(learning)
        report["phase"]["learning"] = learning
        _write_dashboard(report, strategy)
        return report

    top_sc = passed[0]
    top_c = next(c for c in candidates if c["song_id"] == top_sc["song_id"])
    top_c["duration_sec"] = top_sc.get("duration_sec")
    lineage_id = new_production_lineage_id(
        strategy_id=strategy.get("strategy_id", ""),
        song_id=top_sc.get("song_id", ""),
        run_id=run_id,
    )
    report["production_lineage_id"] = lineage_id

    visual = match_visuals(song=top_c, strategy=strategy, cfg=channel_cfg)
    report["phase"]["visual_match"] = visual

    shorts = build_short_candidates(Path(top_c["path"]))
    report["phase"]["short_candidates"] = shorts
    (run_dir / "short_candidates.json").write_text(json.dumps(shorts, indent=2) + "\n", encoding="utf-8")

    edit_map_path = _write_edit_map(
        run_dir=run_dir,
        song=top_c,
        visual=visual,
        strategy=strategy,
        duration=float(top_sc.get("duration_sec") or 300),
    )
    edit_data = json.loads(edit_map_path.read_text(encoding="utf-8"))
    edit_data["production_lineage_id"] = lineage_id
    edit_map_path.write_text(json.dumps(edit_data, indent=2) + "\n", encoding="utf-8")
    report["phase"]["edit_map"] = str(edit_map_path)

    mv_path: Path | None = None
    qc: dict[str, Any] = {}
    if not skip_render:
        ok_r, reason_r = can_spend(renders=1)
        if not ok_r:
            report["status"] = "blocked_render_budget"
            report["blocked_reason"] = reason_r
        else:
            visual_slug = strategy.get("visual_strategy", "visual").replace("_", "-")[:24]
            song_slug = (top_c.get("song_title") or "track").replace(" ", "_")[:24]
            out_name = aml_output_basename(
                strategy_id=strategy.get("strategy_id", "strat"),
                song_slug=song_slug,
                visual_slug=visual_slug,
                run_id=run_id,
            )
            out_path = Path(str(channel_cfg["output_dir"])) / out_name
            opts = RenderOpts(lyrics="none", use_ai_inspiration=False, review_queue=False)
            render_result = render_one(
                channel_cfg,
                music_path=Path(top_c["path"]),
                opts=opts,
                allow_repeat=True,
                output_path=out_path,
                song_title_override=top_c.get("song_title"),
                production_lineage_id=lineage_id,
            )
            record_spend(renders=1, time_sec=time.time() - t0)
            report["phase"]["render"] = render_result
            if render_result.get("status") in ("rendered", "ok"):
                mv_path = Path(str(render_result.get("output_file") or ""))
                if mv_path.is_file():
                    qc = verify_render(mv_path, target_duration_sec=float(render_result.get("duration") or 300))
                    report["phase"]["qc"] = qc
            else:
                record_spend(failures=1)
                append_failure({"run_id": run_id, "phase": "render", "result": render_result})

    # TOP_CANDIDATE memory (not CONFIRMED_WINNER until YouTube performance)
    candidate_dna = extract_winner_dna(
        song={**top_c, **top_sc},
        scorecard=top_sc,
        strategy=strategy,
        visual_match=visual,
        qc=qc,
    )
    _append_jsonl("top_candidates.jsonl", {
        **candidate_dna,
        "run_id": run_id,
        "production_lineage_id": lineage_id,
        "role": "TOP_CANDIDATE",
        "mv_path": str(mv_path) if mv_path else None,
    })

    experiment = {
        "run_id": run_id,
        "production_lineage_id": lineage_id,
        "strategy_id": strategy.get("strategy_id"),
        "experiment_type": strategy.get("experiment_type"),
        "top_candidate_id": top_sc.get("song_id"),
        "candidate_count": len(candidates),
        "passed": len(passed),
        "rejected": len(rejected),
        "mv_path": str(mv_path) if mv_path else None,
        "qc_ok": qc.get("ok"),
    }
    append_experiment(experiment)

    learning = build_learning(
        strategy=strategy,
        scorecards=scorecards,
        winner=top_sc,
        rejected=rejected,
        experiment_meta={
            **gen_meta,
            "confidence_change": 0.05 if top_sc.get("composite_score", 0) > 0.65 else -0.02,
        },
    )
    append_learning(learning)

    report["phase"]["top_candidate"] = top_sc
    report["phase"]["candidate_dna"] = candidate_dna
    report["phase"]["learning"] = learning
    report["status"] = "complete" if (not skip_render and qc.get("ok")) else ("evaluated" if skip_render else "render_qc_failed")
    report["elapsed_sec"] = round(time.time() - t0, 1)

    out_json = run_dir / "run_report.json"
    out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    report["run_report_path"] = str(out_json)

    _write_dashboard(report, strategy)
    return report


def _write_dashboard(report: dict[str, Any], strategy: dict[str, Any]) -> None:
    mem = memory_summary()
    budget = load_budget_state().to_dict()
    mat = maturity_snapshot()
    top_c = (report.get("phase") or {}).get("top_candidate") or {}
    learning = (report.get("phase") or {}).get("learning") or {}
    confirmed = read_jsonl("confirmed_winners.jsonl", limit=5)
    possible = read_jsonl("possible_winners.jsonl", limit=5)
    dash = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "panel": "AUTONOMOUS_MUSIC_LABEL_V2_1",
        "strategy_maturity": mat,
        "current_strategy": {
            "strategy_id": strategy.get("strategy_id"),
            "experiment_type": strategy.get("experiment_type"),
            "genre": strategy.get("genre"),
            "reasoning_summary": strategy.get("reasoning_summary"),
            "confidence": strategy.get("confidence"),
        },
        "experiment_mix": mat.get("experiment_mix"),
        "audience_data_weight": mat.get("signal_weights", {}).get("own_audience"),
        "external_trend_weight": mat.get("signal_weights", {}).get("external_trend"),
        "budget": budget,
        "top_candidates": read_jsonl("top_candidates.jsonl", limit=3),
        "possible_winners": possible,
        "confirmed_winners": confirmed,
        "failure_patterns": [f.get("pattern") for f in read_jsonl("failure_dna.jsonl", limit=5)],
        "lineage_status": report.get("lineage_status"),
        "latest_top_candidate": top_c,
        "latest_learning": learning.get("next_recommendation"),
        "run_status": report.get("status"),
        "memory_counts": {k: v for k, v in mem.items() if isinstance(v, int)},
    }
    DASHBOARD_JSON.write_text(json.dumps(dash, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def status_snapshot() -> dict[str, Any]:
    ensure_dirs()
    strategy = read_jsonl("strategies.jsonl", limit=1)
    latest = strategy[-1] if strategy else {}
    dash = {}
    if DASHBOARD_JSON.is_file():
        dash = json.loads(DASHBOARD_JSON.read_text(encoding="utf-8"))
    return {
        "agent": "music_label_agent_v2_1",
        "latest_strategy": latest,
        "dashboard": dash,
        "memory": memory_summary(),
        "budget": load_budget_state().to_dict(),
        "maturity": maturity_snapshot(),
        "lineage_audit": str(REPORTS_DIR.parent / "autonomous_music_label_v2_1" / "LINEAGE_AUDIT.json"),
    }
