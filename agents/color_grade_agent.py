#!/usr/bin/env python3
"""StateVerge Color Grade Agent — top-tier colorist workflow orchestrator.

Industry pipeline (Resolve-first, ffmpeg fallback):
  1. INGEST   — probe source, never touch original
  2. ANALYZE  — scopes proxy, scene class, noise estimate
  3. PLAN     — 5-node chain: restore → balance → look → polish → output
  4. EXECUTE  — DaVinci Resolve API or ffmpeg dual-LUT
  5. QC       — legal levels, clarity proxy, deliverable gate
  6. REPORT   — JSON grade report + optional reference frames
"""
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from agents.color_grade import (
    DEFAULT_CONFIG,
    REPO_ROOT,
    _resolve_lut_file,
    _resolve_cst_drx_path,
    _restore_cfg,
    ensure_apple_log_restore_lut,
    load_config,
    load_json,
    load_presets,
    run_color_grade,
    setup_logging,
)
from agents.color_grade_analyze import SceneAnalysis, analyze_scene
from agents.color_grade_qc import QcResult, validate_graded_output

AGENT_CONFIG = REPO_ROOT / "config" / "color_grade_agent.json"


def _utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def load_agent_config(path: Path | None = None) -> dict[str, Any]:
    p = path or AGENT_CONFIG
    if not p.is_file():
        return {}
    return load_json(p)


@dataclass
class PipelinePlan:
    """Five-node color pipeline plan (colorist standard)."""

    preset_id: str
    nodes: list[dict[str, str]]
    analysis: dict[str, Any]
    output_path: Path
    restore_lut: str | None = None
    overrides: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "preset_id": self.preset_id,
            "nodes": self.nodes,
            "analysis": self.analysis,
            "output": str(self.output_path),
            "restore_lut": self.restore_lut,
            "overrides": self.overrides,
        }


@dataclass
class GradeAgentJob:
    input_path: Path
    status: str = "pending"
    preset_id: str | None = None
    output_path: Path | None = None
    plan: PipelinePlan | None = None
    qc: QcResult | None = None
    grade_result: dict[str, Any] = field(default_factory=dict)
    report_path: Path | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "input": str(self.input_path),
            "status": self.status,
            "preset_id": self.preset_id,
            "output": str(self.output_path) if self.output_path else None,
            "plan": self.plan.to_dict() if self.plan else None,
            "qc": self.qc.to_dict() if self.qc else None,
            "grade_result": self.grade_result,
            "report_path": str(self.report_path) if self.report_path else None,
            "error": self.error,
        }


def _merge_preset(preset_id: str, overrides: dict[str, Any], presets: dict[str, Any]) -> dict[str, Any]:
    base = dict(presets[preset_id])
    if overrides.get("denoise"):
        base["denoise"] = {**(base.get("denoise") or {}), **overrides["denoise"]}
    if overrides.get("creative") and isinstance(base.get("creative"), dict):
        base["creative"] = {**base["creative"], **overrides["creative"]}
    return base


def build_pipeline_plan(
    analysis: SceneAnalysis,
    *,
    preset_id: str | None = None,
    output_root: Path,
    agent_cfg: dict[str, Any],
    grade_cfg: dict[str, Any],
    presets: dict[str, Any],
) -> PipelinePlan:
    pid = preset_id or analysis.recommended_preset
    if pid not in presets:
        raise ValueError(f"unknown preset {pid!r}")

    from agents.color_grade import output_path_for

    suffix = str(grade_cfg.get("output_suffix") or "_rec709")
    out = output_path_for(analysis.input_path, output_root, preset_id=pid, suffix=suffix)
    restore = str(grade_cfg.get("apple_log_to_rec709_lut") or agent_cfg.get("apple_log_to_rec709_lut") or "").strip()
    restore_path = _resolve_lut_file(restore) if restore else None
    drx_rel = str((_restore_cfg(grade_cfg).get("resolve_drx_template")) or "")
    drx_path = _resolve_lut_file(drx_rel) if drx_rel else None
    restore_method = str((_restore_cfg(grade_cfg).get("method")) or "resolve_rcm")
    restore_ok = (
        restore_method.startswith("resolve_rcm")
        or drx_path
        or (restore_path and restore_path.is_file())
    )

    pipeline_doc = agent_cfg.get("pipeline") or {}
    nodes = [
        {"id": "node1_restore", "role": pipeline_doc.get("node1_restore", "Apple Log → Rec.709")},
        {"id": "node2_balance", "role": pipeline_doc.get("node2_balance", "Balance / pivot")},
        {"id": "node3_look", "role": f"Look: {pid}"},
        {"id": "node4_polish", "role": pipeline_doc.get("node4_polish", "NR → clarity → sharpen")},
        {"id": "node5_output", "role": pipeline_doc.get("node5_output", "Rec.709 4K export")},
    ]

    return PipelinePlan(
        preset_id=pid,
        nodes=nodes,
        analysis=analysis.to_dict(),
        output_path=out,
        restore_lut=str(drx_path or restore_path) if restore_ok else None,
        overrides=analysis.preset_overrides,
    )


def _extract_reference_frames(
    source: Path,
    output_dir: Path,
    *,
    count: int = 3,
    duration: float,
) -> list[str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []
    for i in range(count):
        t = duration * (i + 1) / (count + 1) if duration > 0 else float(i)
        dst = output_dir / f"ref_{i:02d}_{t:.1f}s.jpg"
        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{t:.2f}",
            "-i",
            str(source),
            "-frames:v",
            "1",
            "-q:v",
            "2",
            str(dst),
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=60, check=False)
            if r.returncode == 0 and dst.is_file():
                paths.append(str(dst))
        except (OSError, subprocess.TimeoutExpired):
            continue
    return paths


def run_color_grade_agent(
    input_path: Path,
    *,
    preset_id: str | None = None,
    force: bool = False,
    dry_run: bool = False,
    prefer_resolve: bool | None = None,
    agent_config_path: Path | None = None,
    grade_config_path: Path | None = None,
    output_root: Path | None = None,
    on_progress: Callable[[str, GradeAgentJob], None] | None = None,
) -> GradeAgentJob:
    """Full agent run: analyze → plan → grade → QC → report."""
    agent_cfg = load_agent_config(agent_config_path)
    grade_cfg = load_config(grade_config_path or DEFAULT_CONFIG)
    presets = load_presets(Path(str(grade_cfg.get("presets_file") or "")))
    log_path = REPO_ROOT / str(agent_cfg.get("log_file") or "logs/color_grade_agent.log")
    logger = setup_logging(log_path)

    src = input_path.expanduser().resolve()
    job = GradeAgentJob(input_path=src)

    def _emit(phase: str) -> None:
        if on_progress:
            on_progress(phase, job)

    if not src.is_file():
        job.status = "failed"
        job.error = "input_not_found"
        return job

    _emit("analyze")
    analysis = analyze_scene(src, agent_cfg=agent_cfg)
    logger.info(
        "analyze %s scene=%s exposure=%s noise=%s → preset=%s",
        src.name,
        analysis.scene_class,
        analysis.exposure_bias,
        analysis.noise_level,
        preset_id or analysis.recommended_preset,
    )

    out_root = Path(
        output_root or agent_cfg.get("output_root") or grade_cfg.get("output_root") or "/Volumes/SV_TRANSFER/graded"
    ).expanduser()

    _emit("plan")
    plan = build_pipeline_plan(
        analysis,
        preset_id=preset_id,
        output_root=out_root,
        agent_cfg=agent_cfg,
        grade_cfg=grade_cfg,
        presets=presets,
    )
    job.plan = plan
    job.preset_id = plan.preset_id
    job.output_path = plan.output_path

    if dry_run:
        job.status = "dry_run"
        return job

    # Apply per-shot overrides into ephemeral preset copy for this run only
    merged_preset = _merge_preset(plan.preset_id, plan.overrides, presets)
    presets_work = dict(presets)
    presets_work[plan.preset_id] = merged_preset

    if not plan.restore_lut:
        drx = _resolve_cst_drx_path(grade_cfg)
        if drx is not None:
            plan.restore_lut = str(drx)
        else:
            try:
                plan.restore_lut = str(ensure_apple_log_restore_lut(grade_cfg))
            except OSError:
                pass

    _emit("execute")
    # Temporarily patch presets via custom grade run
    from agents import color_grade as cg_mod

    original_load = cg_mod.load_presets

    def _patched_load(path: Path | None = None) -> dict[str, Any]:
        return presets_work

    cg_mod.load_presets = _patched_load  # type: ignore[method-assign]
    try:
        batch = run_color_grade(
            input_path=src,
            preset_id=plan.preset_id,
            batch=False,
            force=force,
            dry_run=False,
            prefer_resolve=prefer_resolve if prefer_resolve is not None else bool(agent_cfg.get("prefer_resolve", True)),
            config_path=grade_config_path,
            output_root=out_root,
        )
    finally:
        cg_mod.load_presets = original_load  # type: ignore[method-assign]

    if not batch.jobs:
        job.status = "failed"
        job.error = "no_jobs"
        return job

    gj = batch.jobs[0]
    job.grade_result = gj.result
    if gj.status != "ok":
        job.status = "failed"
        job.error = gj.error or "grade_failed"
        return job

    _emit("qc")
    qc = validate_graded_output(
        plan.output_path,
        source_analysis=analysis.to_dict(),
        qc_cfg=agent_cfg.get("qc") or {},
    )
    job.qc = qc

    _emit("report")
    cache = REPO_ROOT / str(agent_cfg.get("cache_dir") or "data/color_grade_agent")
    report_dir = cache / "reports" / src.stem
    report_dir.mkdir(parents=True, exist_ok=True)

    refs: list[str] = []
    if agent_cfg.get("extract_reference_frames", True):
        refs = _extract_reference_frames(src, report_dir / "source_refs", duration=analysis.duration_sec)
    graded_refs = _extract_reference_frames(plan.output_path, report_dir / "graded_refs", duration=analysis.duration_sec)

    report = {
        "version": "stateverge_color_grade_agent_report_v1",
        "generated_at": _utc(),
        "input": str(src),
        "output": str(plan.output_path),
        "preset_id": plan.preset_id,
        "pipeline": plan.to_dict(),
        "grade": gj.result,
        "qc": qc.to_dict(),
        "reference_frames": {"source": refs, "graded": graded_refs},
        "colorist_notes": _colorist_notes(analysis, qc),
    }
    report_path = report_dir / f"{src.stem}_{plan.preset_id}_grade_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    job.report_path = report_path

    job.status = "ok" if qc.ok else "qc_warn"
    if not qc.ok:
        job.error = ";".join(qc.errors)
    elif qc.warnings:
        logger.warning("QC warnings for %s: %s", src.name, qc.warnings)

    logger.info("agent done %s → %s status=%s", src.name, plan.output_path.name, job.status)
    return job


def _colorist_notes(analysis: SceneAnalysis, qc: QcResult) -> list[str]:
    notes: list[str] = []
    if not analysis.meta.get("restore_lut_ok", True):
        pass
    if analysis.noise_level == "high":
        notes.append("High shadow noise detected — NR boosted; avoid sharpening before denoise.")
    if analysis.exposure_bias == "under":
        notes.append("Under-exposed log — clarity lift applied in mids, not shadow lift.")
    if qc.warnings:
        notes.extend(f"QC: {w}" for w in qc.warnings)
    if not notes:
        notes.append("Pipeline within target; review reference frames for final creative approval.")
    return notes


def run_batch_agent(
    folder: Path,
    *,
    preset_id: str | None = None,
    force: bool = False,
    dry_run: bool = False,
    prefer_resolve: bool | None = None,
    **kwargs: Any,
) -> list[GradeAgentJob]:
    from agents.color_grade import discover_videos, load_presets as lp

    grade_cfg = load_config(kwargs.get("grade_config_path"))
    presets = lp(Path(str(grade_cfg.get("presets_file") or "")))
    videos = discover_videos(folder, preset_ids=set(presets.keys()))
    videos.sort(key=lambda p: p.stat().st_size)
    jobs: list[GradeAgentJob] = []
    for v in videos:
        jobs.append(
            run_color_grade_agent(
                v,
                preset_id=preset_id,
                force=force,
                dry_run=dry_run,
                prefer_resolve=prefer_resolve,
                **kwargs,
            )
        )
    return jobs
