"""Editor V2 pipeline — analyze → plan → preview → qc."""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from stateverge.autonomous.media_probe import asset_id_for
from stateverge.editor import EDITOR_VERSION
from stateverge.editor.audio_plan import build_audio_plan
from stateverge.editor.boring_detector import apply_boring_pass
from stateverge.editor.color_qc import color_qc_segments
from stateverge.editor.config import artifacts_dir, load_editor_config
from stateverge.editor.continuity_engine import run_continuity_pass
from stateverge.editor.db import EditorDB
from stateverge.editor.driving_grammar import assign_grammar
from stateverge.editor.edit_score import score_segment, enforce_journey_floor
from stateverge.editor.rhythm import compress_uniform_runs
from stateverge.editor.cut_rhythm_guard import apply_cut_rhythm_guard, detect_over_editing
from stateverge.editor.edit_map import write_edit_map
from stateverge.editor.geo_enrichment import (
    load_geo_evidence,
    enrich_segments,
    build_route_summary,
    write_route_map_artifact,
)
from stateverge.editor.route_timeline import build_route_timeline, write_route_timeline
from stateverge.editor.route_events import detect_route_events, write_route_events
from stateverge.editor.story_arc import build_edit_story_arc, write_story_arc
from stateverge.editor.geo_story_value import apply_geo_story_values
from stateverge.editor.route_continuity import apply_route_continuity_protection
from stateverge.editor.route_evidence import (
    collect_route_evidence,
    fuse_route_states,
    apply_fused_route_to_segments,
    write_route_evidence,
)
from stateverge.editor.continuity_windows import (
    build_continuity_windows,
    apply_continuity_windows,
    write_continuity_windows,
)
from stateverge.editor.micro_gap_repair import repair_micro_gaps
from stateverge.editor.edit_block_builder import (
    build_edit_blocks,
    write_edit_blocks,
    coalesce_same_action_blocks,
    block_rhythm_stats,
    repair_micro_gaps_on_blocks,
    promote_shorten_bridges,
    professionalize_edit_blocks,
)
from stateverge.editor.natural_cut_finder import find_natural_cut_points, apply_natural_cuts_to_blocks
from stateverge.editor.bad_cut import (
    build_event_windows,
    protect_event_windows_on_blocks,
    detect_bad_cut_risks,
)
from stateverge.editor.edl import build_edl, build_edl_from_blocks, write_edl
from stateverge.editor.highlight_detector import apply_highlight_pass
from stateverge.editor.opening_optimizer import opening_candidates, select_cold_open
from stateverge.editor.professional_qc import professional_qc
from stateverge.editor.qc_v2 import edit_qc, try_repair_once
from stateverge.editor.render_adapter import adapt_edl_to_studio_hint, render_preview_from_edl
from stateverge.editor.scene_dna import build_scene_dna
from stateverge.geo.safety import fingerprint_source, assert_unchanged


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _write_report(asset_id: str, report: dict[str, Any], cfg: dict[str, Any]) -> Path:
    d = artifacts_dir(asset_id, cfg)
    p = d / "EDITOR_V2_REPORT.json"
    p.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # also copy under reports root
    from stateverge.autonomous.config import repo_root
    rr = repo_root() / str((cfg.get("paths") or {}).get("reports_root") or "data/editor_v2/reports")
    rr.mkdir(parents=True, exist_ok=True)
    (rr / f"{asset_id}_EDITOR_V2_REPORT.json").write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    return p


def analyze_video(
    path: Path,
    *,
    sample_frames: bool = True,
    frame_stride: int = 3,
    use_pyscene: bool = False,
) -> dict[str, Any]:
    cfg = load_editor_config()
    path = Path(path)
    before = fingerprint_source(path)
    t0 = time.time()
    out = build_scene_dna(
        path,
        sample_frames=sample_frames,
        frame_stride=frame_stride,
        use_pyscene=use_pyscene,
        cfg=cfg,
    )
    assert_unchanged(before, path)
    out["processing_time_sec"] = round(time.time() - t0, 2)
    return out


def plan_video(
    path: Path,
    *,
    dna: dict[str, Any] | None = None,
    sample_frames: bool = False,
    frame_stride: int = 5,
    render_preview: bool = False,
    max_preview_sec: float = 45.0,
    route_mode: str = "C",
) -> dict[str, Any]:
    """
    route_mode:
      A — baseline segment EDL (no EDIT_BLOCK, no route continuity windows)
      B — EDIT_BLOCK + pacing only (no route-story continuity protection)
      C — EDIT_BLOCK + ROUTE_TIMELINE/EVENTS/STORY + CONTINUITY (default)
    """
    cfg = load_editor_config()
    path = Path(path)
    before = fingerprint_source(path)
    t0 = time.time()
    run_id = uuid.uuid4().hex[:12]
    aid = asset_id_for(path)
    db = EditorDB()
    started = _utc()
    route_mode = str(route_mode or "C").upper()
    use_edit_blocks = route_mode in ("B", "C")
    use_route_story = route_mode == "C"

    try:
        if dna is None:
            ana = build_scene_dna(
                path,
                sample_frames=sample_frames,
                frame_stride=frame_stride,
                use_pyscene=False,
                cfg=cfg,
                db=db,
            )
            if not ana.get("ok"):
                report = {
                    "ok": False,
                    "error_code": ana.get("error_code") or "ANALYZE_FAILED",
                    "asset_id": aid,
                    "model_version": EDITOR_VERSION,
                }
                _write_report(aid, report, cfg)
                db.record_run({"run_id": run_id, "asset_id": aid, "started_at": started, "finished_at": _utc(), "ok": False, "report": report, "error_code": report["error_code"]})
                assert_unchanged(before, path)
                return report
            dna = ana["dna"]
        else:
            dna = dna if "segments" in dna else dna.get("dna") or dna

        segments = [dict(s) for s in (dna.get("segments") or [])]
        # Always refresh place/route from geo DB + path evidence (reuse analyzed video info)
        evidence = load_geo_evidence(aid, path)
        segments = enrich_segments(segments, evidence)
        route_summary = build_route_summary(evidence, segments)
        art_dir = artifacts_dir(aid, cfg)
        write_route_map_artifact(aid, evidence, route_summary, art_dir)

        # ROUTE_EVIDENCE fusion (reject OCR noise; prefer UNKNOWN; frame_review allowed)
        orig_dur = float(dna.get("duration_sec") or 0)
        route_ev_pack = collect_route_evidence(aid, evidence)
        route_fused = fuse_route_states(route_ev_pack, duration_sec=orig_dur)
        write_route_evidence(route_ev_pack, route_fused, art_dir)
        segments = apply_fused_route_to_segments(segments, route_fused)

        # ROUTE_TIMELINE → EVENTS → STORY_ARC → GEO_STORY_VALUE (context, not fame→KEEP)
        route_tl = build_route_timeline(segments)
        # Prefer fused spans as authoritative timeline entries when available
        if route_fused.get("spans"):
            route_tl = {
                "schema": "ROUTE_TIMELINE_v1",
                "entries": [
                    {
                        "start": sp["start"],
                        "end": sp["end"],
                        "duration": round(float(sp["end"]) - float(sp["start"]), 3),
                        "location": sp.get("location"),
                        "road": sp.get("road"),
                        "route": sp.get("route"),
                        "direction": sp.get("direction"),
                        "borough": sp.get("borough"),
                        "kind": sp.get("kind"),
                        "confidence": sp.get("confidence"),
                        "status": sp.get("status"),
                        "evidence": sp.get("evidence") or [],
                        "bridge": sp.get("bridge"),
                        "tunnel": sp.get("tunnel"),
                    }
                    for sp in route_fused["spans"]
                ],
                "unknown_sec": route_fused.get("unknown_sec"),
                "known_sec": route_fused.get("known_sec"),
                "unknown_pct": route_fused.get("unknown_pct"),
                "known_pct": route_fused.get("known_pct"),
                "rules": {
                    "no_guessing": True,
                    "unknown_allowed": True,
                    "from_route_evidence_fusion": True,
                },
            }
        write_route_timeline(route_tl, art_dir)
        route_ev = detect_route_events(route_tl, duration_sec=orig_dur)
        write_route_events(route_ev, art_dir)
        story = build_edit_story_arc(duration_sec=orig_dur, timeline=route_tl, events=route_ev)
        write_story_arc(story, art_dir)
        if use_route_story:
            segments = apply_geo_story_values(segments, events=route_ev, arc=story)
        # stamp location label from timeline for EDIT_MAP
        for s in segments:
            from stateverge.editor.route_timeline import _label_for_segment
            lab, conf, kind = _label_for_segment(s)
            s["route_location_label"] = lab
            s["route_location_kind"] = kind
            if lab != "UNKNOWN":
                s["location"] = s.get("location") or lab

        continuity_meta: dict[str, Any] = {}
        continuity_windows: list[dict[str, Any]] = []
        if use_route_story:
            continuity_windows = build_continuity_windows(route_ev)

        type_counts: dict[str, int] = {}
        for s in segments:
            st = str(s.get("scene_type") or "street")
            type_counts[st] = type_counts.get(st, 0) + 1

        # Continuity first (fields), then score, then protect, boring, highlights
        segments = run_continuity_pass(segments)
        scored = []
        for s in segments:
            sc = score_segment(s, type_counts=type_counts, cfg=cfg)
            row = dict(s)
            row.update(sc)
            # if continuity protected, force decision
            if row.get("continuity_protected"):
                row["decision"] = "PROTECTED"
            scored.append(row)
        segments = run_continuity_pass(scored)  # re-apply with interest filled
        # re-score decisions after continuity may have changed
        final = []
        for s in segments:
            sc = score_segment(s, type_counts=type_counts, cfg=cfg)
            row = dict(s)
            row.update(sc)
            if row.get("continuity_protected"):
                row["decision"] = "PROTECTED"
                row["reasons"] = list(row.get("reasons") or []) + ["CONTINUITY_PROTECTED"]
            final.append(row)
        segments = apply_boring_pass(final, cfg=cfg)
        segments = apply_highlight_pass(segments, path_blob=str(path))
        # Route narrative continuity (KEEP_FOR_CONTINUITY) — after base decisions
        if use_route_story:
            segments = apply_route_continuity_protection(segments, events=route_ev)
            segments, continuity_meta = apply_continuity_windows(segments, continuity_windows)
            write_continuity_windows(continuity_windows, continuity_meta, art_dir)
        else:
            continuity_meta = {"continuity_windows": 0, "keep_for_continuity_duration_sec": 0, "route_event_cuts_prevented": 0}
        segments = compress_uniform_runs(
            segments,
            target_keep_ratio=float((cfg.get("thresholds") or {}).get("target_keep_ratio", 0.62)),
            original_duration=float(dna.get("duration_sec") or 0),
        )
        segments = enforce_journey_floor(
            segments,
            original_duration=float(dna.get("duration_sec") or 0),
            min_keep_ratio=float((cfg.get("thresholds") or {}).get("journey_keep_ratio_min", 0.45)),
        )
        # Protect journey bookends
        if segments:
            for idx in (0, len(segments) - 1):
                s = dict(segments[idx])
                s["decision"] = "PROTECTED"
                s["continuity_protected"] = True
                s["reasons"] = list(dict.fromkeys(list(s.get("reasons") or []) + ["journey_bookend", "CONTINUITY_PROTECTED"]))
                segments[idx] = s

        # Professional cut rhythm guard (temporal smoothing)
        rhythm_cfg = cfg.get("rhythm") or {}
        segments = apply_cut_rhythm_guard(
            segments,
            min_keep_run=int(rhythm_cfg.get("min_keep_run", 4)),
            min_remove_run=int(rhythm_cfg.get("min_remove_run", 3)),
            cut_hysteresis=float(rhythm_cfg.get("cut_hysteresis", 6.0)),
            neighbor_smoothing=bool(rhythm_cfg.get("neighbor_smoothing", True)),
        )
        # Re-assert bookends after smoothing
        if segments:
            for idx in (0, len(segments) - 1):
                s = dict(segments[idx])
                s["decision"] = "PROTECTED"
                s["continuity_protected"] = True
                s["keep_for_continuity"] = True
                segments[idx] = s

        # Re-apply route narrative protection after rhythm smoothing
        if use_route_story:
            segments = apply_route_continuity_protection(segments, events=route_ev)
            segments, continuity_meta2 = apply_continuity_windows(segments, continuity_windows)
            continuity_meta = {
                "continuity_windows": continuity_meta.get("continuity_windows", 0),
                "keep_for_continuity_duration_sec": round(
                    float(continuity_meta.get("keep_for_continuity_duration_sec") or 0)
                    + float(continuity_meta2.get("keep_for_continuity_duration_sec") or 0),
                    2,
                ),
                "route_event_cuts_prevented": int(continuity_meta.get("route_event_cuts_prevented") or 0)
                + int(continuity_meta2.get("route_event_cuts_prevented") or 0),
            }
            write_continuity_windows(continuity_windows, continuity_meta, art_dir)

        # MICRO_GAP_REPAIR — absorb meaningless 5s flip islands before blocking
        segments, micro_gap_meta = repair_micro_gaps(segments)

        over_edit = detect_over_editing(segments)

        # persist decisions
        for s in segments:
            db.record_ai_decision(aid, s["segment_id"], str(s.get("decision")), EDITOR_VERSION, {
                "edit_score": s.get("edit_score"),
                "scene_type": s.get("scene_type"),
            })
        db.replace_dna(aid, segments)

        opens = opening_candidates(segments, cfg=cfg, top_n=5)
        cold = select_cold_open(opens)
        grammar = assign_grammar(segments, cold_open=cold)

        # EDIT_BLOCK builder — analysis segments → professional shot units
        art_dir = artifacts_dir(aid, cfg)
        blocks: list[dict[str, Any]] = []
        event_protected = 0
        cut_points: list[dict[str, Any]] = []
        bad_prevented = 0
        bad_cut_meta = {"risk_count": 0, "bad_cuts_prevented": 0, "risks": []}
        blk_stats: dict[str, Any] = {}
        event_windows: list[dict[str, Any]] = []

        if use_edit_blocks:
            blocks = build_edit_blocks(segments, events=route_ev)
            blocks = coalesce_same_action_blocks(blocks)
            blocks, pro_meta = professionalize_edit_blocks(blocks)
            micro_gap_meta["micro_gaps_repaired"] = int(micro_gap_meta.get("micro_gaps_repaired") or 0) + int(
                pro_meta.get("mild_removes_absorbed") or 0
            ) + int(pro_meta.get("shorten_promoted") or 0)
            micro_gap_meta["professionalize"] = pro_meta
            if use_route_story:
                event_windows = build_event_windows(route_ev)
                blocks, event_protected = protect_event_windows_on_blocks(blocks, event_windows)
                blocks = coalesce_same_action_blocks(blocks)
                cut_points = find_natural_cut_points(blocks=blocks, events=route_ev, segments=segments)
                # Prefer route-event boundaries as natural cuts
                blocks = apply_natural_cuts_to_blocks(blocks, cut_points)
                blocks, bad_risks = detect_bad_cut_risks(blocks, events=route_ev, cut_points=cut_points)
                blocks = coalesce_same_action_blocks(blocks)
                bad_prevented = sum(1 for b in blocks if b.get("bad_cut_prevented"))
                bad_cut_meta = {
                    "risk_count": max(0, len([r for r in bad_risks if r.get("flags")])),
                    "bad_cuts_prevented": bad_prevented,
                    "risks": [r for r in bad_risks if r.get("flags")][:40],
                }
            write_edit_blocks(blocks, art_dir)
            (art_dir / "NATURAL_CUT_POINTS.json").write_text(
                json.dumps({"schema": "NATURAL_CUT_POINTS_v1", "points": cut_points}, indent=2) + "\n",
                encoding="utf-8",
            )
            (art_dir / "EVENT_WINDOWS.json").write_text(
                json.dumps({"schema": "EVENT_WINDOWS_v1", "windows": event_windows}, indent=2) + "\n",
                encoding="utf-8",
            )
            (art_dir / "BAD_CUT_RISKS.json").write_text(
                json.dumps(bad_cut_meta, indent=2) + "\n", encoding="utf-8"
            )
            blk_stats = block_rhythm_stats(blocks)

            def _dur_keep_block(b: dict[str, Any]) -> float:
                if b.get("recommended_action") == "SHORTEN":
                    return float(b.get("shorten_to_sec") or max(8.0, float(b["duration"]) * 0.55))
                return float(b["duration"])

            keep_dur = sum(
                _dur_keep_block(b)
                for b in blocks
                if b.get("recommended_action") in ("KEEP", "SHORTEN")
            )
            remove_dur = sum(float(b["duration"]) for b in blocks if b.get("recommended_action") == "REMOVE")
            shorten_dur = sum(float(b["duration"]) for b in blocks if b.get("recommended_action") == "SHORTEN")
        else:
            # Mode A: segment EDL baseline
            def _dur_keep(s: dict[str, Any]) -> float:
                if s.get("decision") == "SHORTEN":
                    return float(s.get("shorten_to_sec") or max(3.0, float(s["duration"]) * 0.55))
                return float(s["duration"])

            keep_dur = sum(
                _dur_keep(s) for s in segments if s.get("decision") in ("KEEP", "SHORTEN", "PROTECTED")
            )
            remove_dur = sum(float(s["duration"]) for s in segments if s.get("decision") == "REMOVE")
            shorten_dur = sum(float(s["duration"]) for s in segments if s.get("decision") == "SHORTEN")
            micro_gap_meta.setdefault("professionalize", {})

        protect_dur = sum(
            float(s["duration"]) for s in segments if s.get("decision") == "PROTECTED"
        )
        orig = float(dna.get("duration_sec") or 0)

        audio = build_audio_plan(
            original_duration=orig,
            timeline_duration=keep_dur,
            cfg=cfg,
        )
        color = color_qc_segments(segments)
        pre_block_edl = build_edl(
            asset_id=aid,
            source=str(path.resolve()),
            segments=segments,
            grammar=grammar,
            cold_open=cold,
            audio_plan=audio,
            quality_prediction={"predicted_duration_sec": round(keep_dur, 2), "color_ok": color.get("ok")},
            model_version=EDITOR_VERSION,
        )
        (art_dir / "edit_plan_pre_block.json").write_text(
            json.dumps(pre_block_edl, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        if use_edit_blocks:
            edl = build_edl_from_blocks(
                asset_id=aid,
                source=str(path.resolve()),
                blocks=blocks,
                segments=segments,
                cold_open=cold,
                audio_plan=audio,
                quality_prediction={"predicted_duration_sec": round(keep_dur, 2), "color_ok": color.get("ok")},
                model_version=EDITOR_VERSION,
                block_stats=blk_stats,
            )
        else:
            edl = pre_block_edl
        edl["route_mode"] = route_mode
        paths = write_edl(edl, cfg=cfg)

        # EDIT_MAP.html (segment + final block + route/story layers)
        map_path = art_dir / "EDIT_MAP.html"
        write_edit_map(
            asset_id=aid,
            source=str(path.resolve()),
            segments=segments,
            cold_open=cold,
            out_path=map_path,
            original_duration=orig,
            route_summary=route_summary,
            route_timeline=route_tl,
            route_events=route_ev,
            story_arc=story,
            edit_blocks=blocks,
            continuity_windows=continuity_windows,
            route_fused=route_fused,
            route_mode=route_mode,
        )

        # Decision tops for validation
        def _top(dec: str, n: int = 20) -> list[dict[str, Any]]:
            rows = [s for s in segments if s.get("decision") == dec]
            if dec == "REMOVE":
                rows = sorted(rows, key=lambda x: float(x.get("edit_score") or 0))
            elif dec == "PROTECTED":
                rows = sorted(rows, key=lambda x: float(x.get("continuity_score") or 0), reverse=True)
            else:
                rows = sorted(rows, key=lambda x: float(x.get("edit_score") or 0))
            out = []
            for s in rows[:n]:
                out.append(
                    {
                        "timestamp": s.get("start_time"),
                        "duration": s.get("duration"),
                        "edit_score": s.get("edit_score"),
                        "decision": s.get("decision"),
                        "reason": ", ".join((s.get("reasons") or [])[:3]),
                        "segment_id": s.get("segment_id"),
                        "scene_type": s.get("scene_type"),
                    }
                )
            return out

        # Score distributions
        def _dist(key: str) -> dict[str, float]:
            vals = [float(s.get(key) or 0) for s in segments]
            if not vals:
                return {}
            vals_sorted = sorted(vals)
            return {
                "min": round(vals_sorted[0], 2),
                "p25": round(vals_sorted[len(vals_sorted) // 4], 2),
                "median": round(vals_sorted[len(vals_sorted) // 2], 2),
                "p75": round(vals_sorted[(3 * len(vals_sorted)) // 4], 2),
                "max": round(vals_sorted[-1], 2),
                "mean": round(sum(vals) / len(vals), 2),
            }

        preview = None
        if render_preview:
            preview = render_preview_from_edl(path, edl, max_preview_sec=max_preview_sec, cfg=cfg)

        qc = edit_qc(
            edl=edl,
            preview_path=Path(preview["path"]) if preview and preview.get("path") else None,
            color_report=color,
            cfg=cfg,
        )
        if not qc.get("upload_ready"):
            repaired = try_repair_once(edl, qc)
            if repaired.get("repaired"):
                edl = repaired["edl"]
                qc = repaired["qc"]
                write_edl(edl, cfg=cfg)

        pro_qc = professional_qc(
            preview_path=Path(preview["path"]) if preview and preview.get("path") else None,
            segments=segments,
            edl=edl,
            edit_blocks=blocks,
            block_stats=blk_stats,
            micro_gap_meta=micro_gap_meta,
            bad_cut_meta=bad_cut_meta,
        )
        (artifacts_dir(aid, cfg) / "qc_report.json").write_text(
            json.dumps({"edit_qc": qc, "professional_qc": pro_qc, "over_editing": over_edit}, indent=2) + "\n",
            encoding="utf-8",
        )

        studio_hint = adapt_edl_to_studio_hint(edl)
        (artifacts_dir(aid, cfg) / "studio_adapter_hint.json").write_text(
            json.dumps(studio_hint, indent=2) + "\n", encoding="utf-8"
        )

        top_hl = sorted(
            [s for s in segments if s.get("is_highlight")],
            key=lambda x: float(x.get("highlight_score") or 0),
            reverse=True,
        )[:8]

        report = {
            "ok": True,
            "error_code": None,
            "run_id": run_id,
            "asset_id": aid,
            "source": str(path.resolve()),
            "model_version": EDITOR_VERSION,
            "processing_time_sec": round(time.time() - t0, 2),
            "segments_analyzed": len(segments),
            "KEEP_duration_sec": round(
                sum(float(s["duration"]) for s in segments if s.get("decision") == "KEEP"), 2
            ),
            "REMOVE_duration_sec": round(remove_dur, 2),
            "SHORTEN_duration_sec": round(shorten_dur, 2),
            "PROTECTED_duration_sec": round(protect_dur, 2),
            "original_duration_sec": round(orig, 2),
            "final_predicted_duration_sec": round(keep_dur, 2),
            "KEEP_pct": round(100.0 * sum(float(s["duration"]) for s in segments if s.get("decision") == "KEEP") / max(1.0, orig), 2),
            "REMOVE_pct": round(100.0 * remove_dur / max(1.0, orig), 2),
            "SHORTEN_pct": round(100.0 * shorten_dur / max(1.0, orig), 2),
            "PROTECTED_pct": round(100.0 * protect_dur / max(1.0, orig), 2),
            "delete_shorten_ratio": round(
                (remove_dur + shorten_dur * 0.5) / max(1.0, orig), 3
            ),
            "score_distributions": {
                "technical_score": _dist("technical_score"),
                "visual_score": _dist("visual_score") if any(s.get("visual_score") is not None for s in segments) else _dist("visual_quality"),
                "interest_score": _dist("interest_score"),
                "continuity_score": _dist("continuity_score"),
                "edit_score": _dist("edit_score"),
            },
            "flags_counts": {
                "stationary": sum(1 for s in segments if float(s.get("stationary_probability") or 0) >= 60),
                "blur": sum(1 for s in segments if float(s.get("blur") or 0) >= 75),
                "shake": sum(1 for s in segments if float(s.get("shake") or 0) >= 70),
                "duplicate_repetitive": sum(1 for s in segments if float(s.get("duplicate_similarity") or 0) >= 85),
                "bridge_tunnel": sum(1 for s in segments if str(s.get("scene_type") or "") in ("bridge", "tunnel")),
                "landmark": sum(1 for s in segments if s.get("landmarks")),
                "geo_evidence": sum(1 for s in segments if float(s.get("geo_confidence") or 0) >= 0.5),
            },
            "top_REMOVE": _top("REMOVE"),
            "top_SHORTEN": _top("SHORTEN"),
            "top_PROTECTED": _top("PROTECTED"),
            "over_editing": over_edit,
            "top_highlights": [
                {
                    "segment_id": s["segment_id"],
                    "start_time": s["start_time"],
                    "score": s.get("highlight_score"),
                    "hits": s.get("highlight_hits"),
                }
                for s in top_hl
            ],
            "opening_selection": cold,
            "opening_candidates": opens,
            "route_place_summary": route_summary,
            "route_timeline": {
                "unknown_pct": route_tl.get("unknown_pct"),
                "known_pct": route_tl.get("known_pct") or route_fused.get("known_pct"),
                "known_sec": route_tl.get("known_sec"),
                "unknown_sec": route_tl.get("unknown_sec"),
                "entry_count": len(route_tl.get("entries") or []),
            },
            "route_evidence": {
                "accepted": (route_ev_pack.get("counts") or {}).get("accepted"),
                "rejected": (route_ev_pack.get("counts") or {}).get("rejected"),
                "observed": (route_ev_pack.get("counts") or {}).get("observed"),
                "inferred": (route_ev_pack.get("counts") or {}).get("inferred"),
                "teleportation_conflicts_rejected": route_fused.get("teleportation_conflicts_rejected"),
                "ocr_accepted": route_fused.get("ocr_accepted"),
                "ocr_rejected": route_fused.get("ocr_rejected"),
                "frame_review_count": route_fused.get("frame_review_count"),
                "osm_matches": route_fused.get("osm_matches"),
                "landmark_matches": route_fused.get("landmark_matches"),
            },
            "continuity_windows": continuity_meta,
            "route_mode": route_mode,
            "route_events": route_ev,
            "edit_story_arc": story,
            "continuity_keep_count": sum(1 for s in segments if s.get("keep_for_continuity")),
            "edit_blocks": {
                "count": len(blocks),
                "analysis_segments": len(segments),
                "rhythm": blk_stats,
                "micro_gaps_repaired": micro_gap_meta.get("micro_gaps_repaired"),
                "event_windows_protected": event_protected,
                "bad_cuts_prevented": bad_prevented,
                "bad_cut_risk_count": bad_cut_meta.get("risk_count"),
                "natural_cut_points": len(cut_points),
            },
            "QC": qc,
            "professional_qc": pro_qc,
            "color_qc": color,
            "preview": preview,
            "edit_map": str(map_path),
            "artifacts": {k: str(v) for k, v in paths.items()},
            "source_fingerprint_unchanged": True,
        }
        _write_report(aid, report, cfg)
        db.record_run({"run_id": run_id, "asset_id": aid, "started_at": started, "finished_at": _utc(), "ok": True, "report": report, "error_code": None})
        assert_unchanged(before, path)
        return report
    except Exception as exc:
        report = {
            "ok": False,
            "error_code": "EDITOR_PIPELINE_EXCEPTION",
            "error": repr(exc),
            "asset_id": aid,
            "model_version": EDITOR_VERSION,
        }
        try:
            _write_report(aid, report, cfg)
            db.record_run({"run_id": run_id, "asset_id": aid, "started_at": started, "finished_at": _utc(), "ok": False, "report": report, "error_code": report["error_code"]})
        except Exception:
            pass
        try:
            assert_unchanged(before, path)
        except Exception as se:
            report["error_code"] = "SOURCE_MODIFIED"
            report["safety_error"] = repr(se)
        return report


def status() -> dict[str, Any]:
    cfg = load_editor_config()
    from stateverge.autonomous.config import repo_root
    dbp = repo_root() / str((cfg.get("paths") or {}).get("db_path") or "data/editor_v2/db/editor_v2.sqlite")
    art = repo_root() / str((cfg.get("paths") or {}).get("artifacts_root") or "artifacts/editor_v2")
    n_art = len(list(art.glob("*/edit_plan.json"))) if art.is_dir() else 0
    return {
        "editor_version": EDITOR_VERSION,
        "config": "config/editor_v2.yaml",
        "db_path": str(dbp),
        "db_exists": dbp.is_file(),
        "artifacts_with_plans": n_art,
        "commands": ["analyze", "plan", "preview", "qc", "status", "test", "benchmark"],
    }
