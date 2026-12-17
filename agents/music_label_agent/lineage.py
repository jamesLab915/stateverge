"""PRODUCTION_LINEAGE_ID and full pipeline lineage audit."""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.music_label_agent.paths import REPORTS_DIR, RUNS_DIR, ensure_dirs


def new_production_lineage_id(*, strategy_id: str, song_id: str, run_id: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "", f"{strategy_id}{song_id}{run_id}".lower())[:24]
    return f"pl_{slug}_{uuid.uuid4().hex[:8]}"


def aml_output_basename(
    *,
    strategy_id: str,
    song_slug: str,
    visual_slug: str,
    run_id: str,
    fmt: str = "mp4",
) -> str:
    sid = strategy_id.replace("strat_", "")[:20]
    run_short = run_id.replace("T", "_").replace("Z", "")[:15]
    return f"AML_{sid}_{song_slug}_{visual_slug}_{run_short}.{fmt}"


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", (s or "unknown").lower()).strip("_")[:40]


def audit_run(run_report_path: Path) -> dict[str, Any]:
    """Trace STRATEGY → RENDER for one run; detect legacy template leakage."""
    report = json.loads(run_report_path.read_text(encoding="utf-8"))
    phase = report.get("phase") or {}
    strategy = phase.get("strategy") or {}
    steps: list[dict[str, Any]] = []

    def step(name: str, **kwargs: Any) -> None:
        steps.append({"step": name, "timestamp": datetime.now(timezone.utc).isoformat(), **kwargs})

    step(
        "STRATEGY",
        strategy_id=strategy.get("strategy_id"),
        output=strategy,
        legacy_template_used=False,
        fallback_used=False,
    )

    gen = phase.get("generate") or {}
    legacy_paths = [p for p in gen.get("candidate_paths") or [] if "phonk" in p.lower() or "highway" in p.lower()]
    step(
        "SONG_DISCOVERY",
        source=gen.get("source"),
        input={"strategy_id": strategy.get("strategy_id"), "candidate_count": strategy.get("candidate_count")},
        output={"paths": gen.get("candidate_paths")},
        legacy_template_used=bool(legacy_paths),
        fallback_used="phonk_highway" in str(gen.get("note") or "").lower() or bool(legacy_paths),
        note="Hardcoded phonk_highway_diff discovery path" if legacy_paths else None,
    )

    eval_phase = phase.get("evaluation") or {}
    top = eval_phase.get("top_3") or []
    winner = phase.get("top_candidate") or phase.get("winner") or (top[0] if top else {})
    step(
        "SONG_SCORECARD",
        input={"candidate_count": len(eval_phase.get("scorecards") or [])},
        output={"top_candidate": winner, "top_3": top[:3]},
        song_id=winner.get("song_id"),
        legacy_template_used=False,
    )

    visual = phase.get("visual_match") or {}
    step(
        "VISUAL_MATCH",
        input={"visual_strategy": strategy.get("visual_strategy"), "song_id": winner.get("song_id")},
        output={"match_score": visual.get("match_score"), "video_assets": visual.get("video_assets", [])[:5]},
        video_asset_ids=visual.get("scene_ids", [])[:5],
        legacy_template_used=False,
    )

    edit_map = phase.get("edit_map")
    step("EDIT_MAP", output={"path": edit_map}, song_id=winner.get("song_id"))

    render = phase.get("render") or {}
    render_out = render.get("output_file") or ""
    title_used = render.get("song_title") or winner.get("song_title")
    filename_legacy = "phonk" in render_out.lower() or "highway" in render_out.lower()
    strategy_genre = f"{strategy.get('genre')}/{strategy.get('subgenre')}"
    audio_legacy = "phonk" in str(winner.get("path") or "").lower()

    step(
        "RENDER",
        input={
            "music": winner.get("path"),
            "song_title": title_used,
            "visual_strategy": strategy.get("visual_strategy"),
        },
        output={"output_file": render_out, "duration": render.get("duration")},
        song_id=winner.get("song_id"),
        legacy_template_used=filename_legacy or audio_legacy,
        fallback_used=filename_legacy and title_used != winner.get("song_title"),
    )

    qc = phase.get("qc") or {}
    step("QC", output=qc, song_id=winner.get("song_id"))

    warnings: list[str] = []
    failures: list[str] = []

    if audio_legacy and "phonk" not in strategy_genre.lower():
        warnings.append(
            "Strategy genre is non-phonk but candidate audio from trend_phonk_highway_diff library"
        )
    if filename_legacy:
        warnings.append(f"Render filename contains phonk/highway legacy tokens: {render_out}")
    if strategy.get("visual_strategy") == "rain_wet_asphalt" and render.get("source_videos"):
        srcs = render.get("source_videos") or (render.get("registry") or {}).get("source_videos") or []
        if any("DJI" in str(s) for s in srcs):
            warnings.append("Visual strategy rain_wet_asphalt but DJI POV source used in render")

    if not winner:
        failures.append("No top candidate in run report")
    if not render_out:
        failures.append("No render output")

    if failures:
        verdict = "LINEAGE_FAIL"
    elif warnings:
        verdict = "LINEAGE_WARNING"
    else:
        verdict = "LINEAGE_PASS"

    return {
        "run_id": report.get("run_id"),
        "strategy_id": strategy.get("strategy_id"),
        "audited_at": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "warnings": warnings,
        "failures": failures,
        "strategy_summary": {
            "experiment_type": strategy.get("experiment_type"),
            "genre": strategy.get("genre"),
            "subgenre": strategy.get("subgenre"),
            "visual_strategy": strategy.get("visual_strategy"),
        },
        "top_candidate": {
            "song_id": winner.get("song_id"),
            "song_title": winner.get("song_title"),
            "composite_score": winner.get("composite_score"),
        },
        "render_output": render_out,
        "steps": steps,
    }


def write_lineage_audit(audit: dict[str, Any], *, out_dir: Path | None = None) -> tuple[Path, Path]:
    ensure_dirs()
    out = out_dir or (REPORTS_DIR.parent / "autonomous_music_label_v2_1")
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / "LINEAGE_AUDIT.json"
    json_path.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Lineage Audit",
        "",
        f"**Verdict:** {audit.get('verdict')}",
        f"**Run:** {audit.get('run_id')}",
        f"**Strategy:** {audit.get('strategy_id')}",
        "",
        "## Strategy",
        f"- Genre: {audit.get('strategy_summary', {}).get('genre')} / {audit.get('strategy_summary', {}).get('subgenre')}",
        f"- Visual: {audit.get('strategy_summary', {}).get('visual_strategy')}",
        "",
        "## Top Candidate",
        f"- {audit.get('top_candidate', {}).get('song_title')} (score {audit.get('top_candidate', {}).get('composite_score')})",
        "",
        "## Render",
        f"- `{audit.get('render_output')}`",
        "",
    ]
    if audit.get("warnings"):
        lines.extend(["## Warnings", ""] + [f"- {w}" for w in audit["warnings"]] + ["", ""])
    if audit.get("failures"):
        lines.extend(["## Failures", ""] + [f"- {f}" for f in audit["failures"]] + ["", ""])
    lines.extend(["## Pipeline Steps", ""])
    for s in audit.get("steps") or []:
        lines.append(f"### {s.get('step')}")
        if s.get("legacy_template_used"):
            lines.append("- legacy_template_used: **yes**")
        if s.get("fallback_used"):
            lines.append("- fallback_used: **yes**")
        lines.append("")

    md_path = out / "LINEAGE_AUDIT.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return json_path, md_path
