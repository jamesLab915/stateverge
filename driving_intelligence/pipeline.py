"""Scan / analyze / route / opportunity / make — the V3 production line."""

from __future__ import annotations

import hashlib
import json
import sys
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parents[1]
_SRC = _REPO / "src"
for p in (_REPO, _SRC):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from driving_intelligence.backends import embed_scene
from driving_intelligence.compute_capabilities import detect as detect_caps
from driving_intelligence.config import (
    assert_unchanged,
    cache_root,
    fingerprint_source,
    load_config,
    output_dir,
    repo_root,
)
from driving_intelligence.editor.edit_planner import plan_edit
from driving_intelligence.editor.edit_reviewer import review_and_revise
from driving_intelligence.editor.long_renderer import render_long
from driving_intelligence.editor.qc import run_qc
from driving_intelligence.geo.geo_resolver import resolve_timestamp, resolve_video
from driving_intelligence.geo.route_builder import build_route
from driving_intelligence.map_visual.route_map_renderer import render_route_map
from driving_intelligence.memory import DrivingMemory
from driving_intelligence.narration.narration_planner import plan_narration
from driving_intelligence.narration.narration_timeline import write_script_json, write_srt
from driving_intelligence.narration.narration_writer import write_script
from driving_intelligence.narration.tts_backend import synthesize
from driving_intelligence.opportunity.route_opportunity import build_opportunities
from driving_intelligence.poi.poi_resolver import seed_and_resolve
from driving_intelligence.publishing.chapter_agent import make_chapters, make_tags
from driving_intelligence.publishing.description_agent import make_description
from driving_intelligence.publishing.title_agent import make_title
from driving_intelligence.retrieval.footage_index import FootageIndex
from driving_intelligence.retrieval.scene_search import search_scenes
from driving_intelligence.schemas import NO_GPS, UNKNOWN, DrivingScene
from driving_intelligence.story.route_story_planner import plan_story
from driving_intelligence.video_understanding.frame_sampler import content_hash, sample_frames
from driving_intelligence.video_understanding.motion_analyzer import analyze_motion
from driving_intelligence.video_understanding.object_analyzer import analyze_objects
from driving_intelligence.video_understanding.ocr_analyzer import analyze_ocr, collect_texts
from driving_intelligence.video_understanding.quality_analyzer import aggregate_quality, usable_ratio
from driving_intelligence.video_understanding.scene_detector import detect_scenes
from driving_intelligence.video_understanding.vision_analyzer import analyze_frames

from research.lfg_adapter import availability as lfg_availability

VIDEO_EXTS = {".mp4", ".mov", ".m4v"}


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _dump(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def _skip_name(name: str, cfg: dict[str, Any]) -> bool:
    low = name.lower()
    for p in cfg.get("skip_name_prefixes") or ["."]:
        if name.startswith(str(p)):
            return True
    for s in cfg.get("skip_name_suffixes") or [".lrf"]:
        if low.endswith(str(s).lower()):
            return True
    return False


def _day_night_from_name(name: str, lighting: str | None) -> str:
    # DJI_YYYYMMDDHHMMSS
    parts = name.replace("-", "_").split("_")
    hour = None
    for part in parts:
        if part.isdigit() and len(part) >= 10:
            try:
                hour = int(part[8:10])
            except Exception:
                hour = None
    if hour is not None:
        if hour >= 21 or hour < 5:
            return "night"
        if 5 <= hour < 8:
            return "dawn"
        if 17 <= hour < 21:
            return "dusk"
        return "day"
    if lighting in ("night", "dusk", "day", "bright_day"):
        return "night" if lighting == "night" else ("dusk" if lighting == "dusk" else "day")
    return UNKNOWN


def iter_source_videos(cfg: dict[str, Any], *, limit: int | None = None) -> list[Path]:
    out: list[Path] = []
    seen: set[tuple[int, int]] = set()
    min_bytes = int(cfg.get("min_catalog_bytes") or 0)
    recursive = bool(cfg.get("source_recursive", True))
    for d in cfg.get("source_dirs") or []:
        root = Path(d)
        if not root.is_dir():
            continue
        it = root.rglob("*") if recursive else root.iterdir()
        for p in it:
            try:
                if not p.is_file():
                    continue
            except OSError:
                continue
            if _skip_name(p.name, cfg):
                continue
            if p.suffix.lower() not in VIDEO_EXTS:
                continue
            try:
                st = p.stat()
            except OSError:
                continue
            if st.st_size < min_bytes:
                continue
            key = (st.st_dev, st.st_ino)
            if key in seen:
                continue
            seen.add(key)
            out.append(p)
            if limit and len(out) >= limit:
                return out
    return out


def probe_video(path: Path) -> dict[str, Any]:
    try:
        from stateverge.autonomous.media_probe import asset_id_for, probe

        pr = probe(path)
        aid = asset_id_for(path)
        return {
            "video_id": aid,
            "probe_ok": bool(pr.get("probe_ok")),
            "duration": float(pr.get("duration_sec") or 0),
            "width": pr.get("width"),
            "height": pr.get("height"),
            "fps": pr.get("fps"),
            "codec": pr.get("video_codec") or pr.get("codec"),
            "raw": pr,
        }
    except Exception as exc:
        return {"video_id": hashlib.sha1(str(path).encode()).hexdigest()[:16], "probe_ok": False, "error": repr(exc), "duration": 0}


def scan(cfg: dict[str, Any] | None = None, *, limit: int | None = None, mem: DrivingMemory | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    mem = mem or DrivingMemory()
    limit = limit if limit is not None else int(cfg.get("scan_limit_default") or 80)
    paths = iter_source_videos(cfg, limit=limit)
    n = 0
    hours = 0.0
    for p in paths:
        st = p.stat()
        pr = probe_video(p)
        vid = pr["video_id"]
        mem.upsert_video({
            "video_id": vid,
            "source_path": str(p.resolve()),
            "file_name": p.name,
            "file_size": int(st.st_size),
            "mtime": float(st.st_mtime),
            "duration": pr.get("duration"),
            "width": pr.get("width"),
            "height": pr.get("height"),
            "fps": pr.get("fps"),
            "codec": pr.get("codec"),
            "gps_status": None,
            "analyze_status": (mem.get_video(vid) or {}).get("analyze_status") or "SCANNED",
            "last_scanned_at": _utc(),
            "probe_json": {k: pr.get(k) for k in ("probe_ok", "duration", "width", "height", "codec", "error")},
        })
        n += 1
        hours += float(pr.get("duration") or 0) / 3600.0
    return {"ok": True, "videos_scanned": n, "raw_hours": round(hours, 3), "limit": limit}


def _filename_understanding(path: Path) -> dict[str, Any]:
    try:
        from stateverge.autonomous.understanding import understand_asset

        return understand_asset(path, None)
    except Exception:
        return {}


def analyze_one(
    path: Path,
    *,
    cfg: dict[str, Any],
    mem: DrivingMemory,
    force: bool = False,
    dense: bool = False,
) -> dict[str, Any]:
    before = fingerprint_source(path)
    st = path.stat()
    pr = probe_video(path)
    vid = pr["video_id"]
    ahash = content_hash(path, int(st.st_size), float(st.st_mtime))
    if not force and mem.should_skip_analyze(vid, int(st.st_size), float(st.st_mtime), ahash):
        return {"ok": True, "video_id": vid, "skipped": True, "scenes": mem.scenes_for(vid)}

    duration = float(pr.get("duration") or 0)
    interval = float(cfg.get("selected_interval_sec" if dense else "analyze_interval_sec") or 20)
    max_f = int(cfg.get("selected_max_frames" if dense else "analyze_max_frames") or 36)
    frames = sample_frames(
        path, video_id=vid, duration_sec=duration, interval_sec=interval,
        max_frames=max_f, max_width=int(cfg.get("analyze_max_width") or 640),
    )
    vision = analyze_frames(frames)
    ocr_rows = analyze_ocr(vision, max_frames=8 if not dense else 12)
    ocr_texts, signs = collect_texts(ocr_rows)
    objects = analyze_objects(vision)
    geo = resolve_video(path, video_id=vid, duration_sec=duration)
    gps_status = geo.get("gps_status") or NO_GPS
    und = _filename_understanding(path)

    windows = detect_scenes(path, duration, window_sec=30.0, use_pyscene=False)
    scenes: list[dict[str, Any]] = []
    for i, w in enumerate(windows):
        mid = (float(w["start_time"]) + float(w["end_time"])) / 2.0
        nearby = [fr for fr in vision if abs(float(fr.get("timestamp_sec") or 0) - mid) <= 20]
        if not nearby and vision:
            nearby = [min(vision, key=lambda fr: abs(float(fr.get("timestamp_sec") or 0) - mid))]
        q = aggregate_quality(nearby)
        motion = analyze_motion(duration=float(w["duration"]), frames=nearby)
        geo_t = resolve_timestamp(geo.get("gps") or {}, mid)
        lighting = nearby[0].get("lighting") if nearby else None
        weather_g = nearby[0].get("weather_guess") if nearby else None
        rain = True if weather_g and "rain" in str(weather_g) else None
        if rain is None and any("rain" in str(x).lower() for x in ocr_texts):
            rain = True
        day_night = _day_night_from_name(path.name, lighting)
        # path understanding as weak evidence only
        roads = [r.get("label") for r in (und.get("roads") or []) if r.get("label")]
        locs = [r.get("label") for r in (und.get("locations") or []) if r.get("label")]
        boros = [r.get("label") for r in (und.get("boroughs") or []) if r.get("label")]
        scene_type = "street"
        bridge = geo_t.get("bridge")
        tunnel = geo_t.get("tunnel")
        if objects.get("tunnel_like") and not tunnel:
            tunnel = None  # don't name a tunnel without evidence
            scene_type = "possible_dark_passage"
        if any("bridge" in str(x).lower() for x in roads + locs):
            scene_type = "bridge"
        highway = any(x in " ".join(str(r) for r in roads).upper() for x in ("FDR", "BQE", "HWY", "PKWY"))

        desc_bits = [day_night, lighting, scene_type]
        if geo_t.get("neighborhood"):
            desc_bits.append(str(geo_t["neighborhood"]))
        if geo_t.get("road_name"):
            desc_bits.append(str(geo_t["road_name"]))
        description = " ".join(str(x) for x in desc_bits if x and x != UNKNOWN)

        interesting = 0.0
        if q.get("visual_quality"):
            interesting += 0.004 * float(q["visual_quality"])
        if rain:
            interesting += 0.15
        if day_night == "night":
            interesting += 0.1
        if scene_type == "bridge":
            interesting += 0.2
        interesting = min(1.0, interesting)

        evidence = {
            "kind": "HEURISTIC" if gps_status == NO_GPS else "REAL_SIGNAL",
            "sources": list((geo.get("gps") or {}).get("sources") or []) + ["frame_sample", "quality_pillow"],
            "notes": [],
            "ocr_n": len(ocr_rows),
            "lfg": "NOT_AVAILABLE",
        }
        if gps_status == NO_GPS:
            evidence["notes"].append("NO_GPS")
        if und:
            evidence["notes"].append("path_metadata_weak")

        sc = DrivingScene(
            scene_id=f"{vid}_{w['segment_id']}",
            video_id=vid,
            source_path=str(path),
            start_time=float(w["start_time"]),
            end_time=float(w["end_time"]),
            duration=float(w["duration"]),
            latitude=geo_t.get("latitude"),
            longitude=geo_t.get("longitude"),
            heading=geo_t.get("heading"),
            speed=geo_t.get("speed"),
            country=geo_t.get("country"),
            state=geo_t.get("state"),
            city=geo_t.get("city"),
            borough=geo_t.get("borough") or (boros[0] if boros else None),
            neighborhood=geo_t.get("neighborhood"),
            road_name=geo_t.get("road_name") or (roads[0] if roads else None),
            road_type=geo_t.get("road_type"),
            day_night=day_night,
            weather=weather_g if weather_g and weather_g != "unknown" else None,
            rain=rain,
            lighting=lighting,
            camera_motion=motion.get("camera_motion"),
            vehicle_motion=motion.get("vehicle_motion_label"),
            visual_quality=q.get("visual_quality"),
            sharpness=q.get("sharpness"),
            exposure=q.get("exposure"),
            stability=q.get("stability"),
            bridge=bridge,
            tunnel=tunnel,
            highway=bool(highway) or None,
            city_street=True if scene_type == "street" else None,
            landmarks=list(locs),
            ocr_text=ocr_texts[:8],
            road_signs=signs[:8],
            scene_description=description or None,
            tourism_value=0.2 if locs else 0.05,
            route_value=0.5 if geo_t.get("road_name") else 0.2,
            visual_value=round((q.get("visual_quality") or 50) / 100.0, 3),
            narration_value=0.15 if locs else 0.05,
            editing_value=round(interesting, 3),
            interestingness_score=round(interesting, 3),
            confidence=0.55 if gps_status != NO_GPS else 0.35,
            evidence=evidence,
            gps_status=gps_status,
        ).to_dict()
        emb = embed_scene(sc)
        sc["embedding_id"] = emb["embedding_id"]
        scenes.append(sc)

    scenes, _pois = seed_and_resolve(mem, scenes)
    idx = FootageIndex(mem)
    idx.index_scenes(scenes)
    mem.replace_scenes(vid, scenes)
    mem.upsert_video({
        "video_id": vid,
        "source_path": str(path.resolve()),
        "file_name": path.name,
        "file_size": int(st.st_size),
        "mtime": float(st.st_mtime),
        "duration": duration,
        "width": pr.get("width"),
        "height": pr.get("height"),
        "fps": pr.get("fps"),
        "codec": pr.get("codec"),
        "gps_status": gps_status,
        "analyze_status": "DONE",
        "analyze_hash": ahash,
        "last_scanned_at": _utc(),
        "last_analyzed_at": _utc(),
        "probe_json": {"duration": duration, "gps_status": gps_status, "n_scenes": len(scenes)},
    })
    route = build_route(vid, str(path), scenes, gps_status)
    mem.upsert_route(route)
    assert_unchanged(before, path)
    return {
        "ok": True,
        "video_id": vid,
        "skipped": False,
        "n_scenes": len(scenes),
        "gps_status": gps_status,
        "scenes": scenes,
        "route": route,
        "n_frames": len(frames),
    }


def analyze(cfg: dict[str, Any] | None = None, *, limit: int | None = None, force: bool = False, mem: DrivingMemory | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    mem = mem or DrivingMemory()
    limit = limit if limit is not None else int(cfg.get("analyze_limit_default") or 8)
    # pick longest scanned videos that still exist
    with mem.connect() as conn:
        rows = conn.execute(
            "SELECT video_id, source_path, duration, file_size, mtime FROM videos "
            "ORDER BY duration DESC"
        ).fetchall()
    results = []
    n_ok = n_skip = n_fail = 0
    for row in rows:
        if len(results) >= limit:
            break
        path = Path(row["source_path"])
        if not path.is_file():
            continue
        try:
            out = analyze_one(path, cfg=cfg, mem=mem, force=force, dense=False)
            results.append({k: out.get(k) for k in ("ok", "video_id", "skipped", "n_scenes", "gps_status")})
            if out.get("skipped"):
                n_skip += 1
            elif out.get("ok"):
                n_ok += 1
            else:
                n_fail += 1
        except Exception as exc:
            n_fail += 1
            results.append({"ok": False, "video_id": row["video_id"], "error": repr(exc)})
    return {"ok": n_fail == 0, "analyzed": n_ok, "skipped": n_skip, "failed": n_fail, "results": results}


def build_routes(mem: DrivingMemory | None = None) -> dict[str, Any]:
    mem = mem or DrivingMemory()
    n = 0
    with mem.connect() as conn:
        rows = conn.execute("SELECT video_id, source_path, gps_status FROM videos WHERE analyze_status='DONE'").fetchall()
    for row in rows:
        scenes = mem.scenes_for(row["video_id"])
        if not scenes:
            continue
        rt = build_route(row["video_id"], row["source_path"], scenes, row["gps_status"] or NO_GPS)
        mem.upsert_route(rt)
        n += 1
    return {"ok": True, "routes": n}


def build_opps(mem: DrivingMemory | None = None) -> list[dict[str, Any]]:
    mem = mem or DrivingMemory()
    routes = mem.routes()
    videos = []
    with mem.connect() as conn:
        for r in conn.execute("SELECT * FROM videos").fetchall():
            videos.append(dict(r))
    scenes_by = {v["video_id"]: mem.scenes_for(v["video_id"]) for v in videos}
    opps = build_opportunities(routes, videos, scenes_by)
    for o in opps:
        mem.upsert_opportunity(o)
    return opps


def _write_why(path: Path, opp: dict[str, Any]) -> None:
    lines = [
        "# WHY_THIS_ROUTE",
        "",
        f"- route_candidate_id: {opp.get('route_candidate_id')}",
        f"- route_name: {opp.get('route_name')}",
        f"- recommendation: {opp.get('recommendation')}",
        f"- route_score: {opp.get('route_score')}",
        f"- why_now: {opp.get('why_now')}",
        "",
        "## Evidence kinds",
        json.dumps((opp.get("evidence") or {}), indent=2, ensure_ascii=False),
        "",
        "Selection is BEST_AVAILABLE_ROUTE from scanned footage (no human-picked timestamps).",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def make_auto(cfg: dict[str, Any] | None = None, *, scan_limit: int | None = None, analyze_limit: int | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    mem = DrivingMemory()
    out_dir = output_dir(cfg)
    run_id = "run_" + uuid.uuid4().hex[:10]
    lineage_id = "lin_" + uuid.uuid4().hex[:12]
    mem.start_run(run_id, lineage_id)
    caps = detect_caps()
    lfg = lfg_availability()
    failed_modules: list[str] = []
    fallbacks: list[str] = []
    report: dict[str, Any] = {
        "run_id": run_id,
        "PRODUCTION_LINEAGE_ID": lineage_id,
        "started_at": _utc(),
        "compute": caps,
        "lfg": lfg,
    }

    def step(name: str, fn):
        mem.step_start(run_id, name)
        try:
            val = fn()
            mem.step_finish(run_id, name, status="DONE", payload=val if isinstance(val, dict) else {"ok": True})
            return val
        except Exception as exc:
            tb = traceback.format_exc()
            mem.step_finish(run_id, name, status="ERROR", error=repr(exc), payload={"tb": tb[-2000:]})
            failed_modules.append(name)
            raise

    try:
        scan_res = step("scan", lambda: scan(cfg, limit=scan_limit, mem=mem))
        ana_res = step("analyze", lambda: analyze(cfg, limit=analyze_limit, mem=mem))
        step("routes", lambda: build_routes(mem))
        opps = step("opportunities", lambda: build_opps(mem))
        if not opps:
            raise RuntimeError("no_route_opportunities")
        best = opps[0]
        _write_why(out_dir / "WHY_THIS_ROUTE.md", best)

        path = Path(str(best.get("source_path") or ""))
        if not path.is_file():
            raise RuntimeError(f"selected_source_missing:{path}")
        before = fingerprint_source(path)
        dense = step("analyze_selected", lambda: analyze_one(path, cfg=cfg, mem=mem, force=False, dense=True))
        scenes = dense.get("scenes") or mem.scenes_for(best["video_id"])
        scenes, pois = seed_and_resolve(mem, scenes)
        route = dense.get("route") or build_route(best["video_id"], str(path), scenes, dense.get("gps_status") or NO_GPS)
        mem.upsert_route(route)

        style = str(cfg.get("video_mode") or "DRIVE_ONLY")
        target = float(cfg.get("target_duration_max_sec") or 3600)
        story = step("story", lambda: plan_story(
            opportunity=best, timeline=route, scenes=scenes, pois=pois,
            target_duration=min(target, float(best.get("source_duration") or 0)),
            style=style,
        ))
        # retrieval sanity queries (real index, not mock)
        retrieval_demo = {
            q: search_scenes(q, scenes, limit=5)
            for q in ["night", "rain", "bridge", "tunnel"]
        }
        edit = step("edit_plan", lambda: plan_edit(
            scenes=scenes, story=story, cfg=cfg, source_path=str(path), video_id=best["video_id"],
        ))
        edit = review_and_revise(edit, scenes, cfg)

        gps_points = []
        try:
            from driving_intelligence.geo.mapillary_adapter import extract_points

            gps_points = (extract_points(path).get("points") or [])
        except Exception:
            pass
        map_res = render_route_map(route, gps_points, out_dir / "route_map.png")
        if not map_res.get("ok"):
            fallbacks.append("map_render")
            failed_modules.append("map_visual")

        nar_plan = plan_narration(
            story=story, scenes=scenes, pois=pois,
            coverage_max=float(cfg.get("narration_coverage_max") or 0.35),
            style=style,
        )
        script = write_script(nar_plan)
        write_script_json(script, out_dir / "narration_script.json")
        write_srt(script, out_dir / "narration.srt")
        tts = synthesize(script, cache_root(cfg) / "tts")
        if tts.get("status") != "OK":
            fallbacks.append("tts_disabled")

        final_path = out_dir / "final.mp4"
        render_res = step("render", lambda: render_long(
            source=path,
            shots=edit.get("shots") or [],
            dest=final_path,
            cfg=cfg,
            original_gain=float(cfg.get("original_audio_gain") or 0.04),
        ))
        if not render_res.get("ok"):
            raise RuntimeError(f"render_failed:{render_res}")
        if render_res.get("fallback"):
            fallbacks.append(str(render_res["fallback"]))

        qc = step("qc", lambda: run_qc(dest=final_path, edit_plan=edit, gps_status=route.get("gps_status") or NO_GPS))
        assert_unchanged(before, path)

        chapters = make_chapters(route)
        title = make_title(best, route, float(edit.get("total_sec") or 0))
        desc = make_description(best, route, pois, chapters)
        tags = make_tags(best, pois)
        (out_dir / "title.txt").write_text(title + "\n", encoding="utf-8")
        (out_dir / "description.txt").write_text(desc, encoding="utf-8")
        (out_dir / "chapters.txt").write_text(chapters, encoding="utf-8")

        _dump(out_dir / "route_timeline.json", route)
        _dump(out_dir / "scene_manifest.json", {"n": len(scenes), "scenes": scenes})
        from driving_intelligence.poi.poi_knowledge import catalog as poi_catalog

        _dump(out_dir / "poi_manifest.json", {
            "n_matched": len(pois),
            "matched": pois,
            "n_knowledge": len(poi_catalog()),
            "knowledge": poi_catalog(),
            "note": "matched POIs require GPS radius or OCR/text evidence; catalog is sourced Wikipedia/Wikidata only",
        })
        _dump(out_dir / "route_opportunity.json", best)
        _dump(out_dir / "story_plan.json", story)
        _dump(out_dir / "edit_plan.json", edit)
        _dump(out_dir / "edit_qc.json", qc)
        _dump(out_dir / "retrieval_demo.json", retrieval_demo)

        counts = mem.counts()
        gps_n = 0
        with mem.connect() as conn:
            gps_n = int(conn.execute("SELECT COUNT(*) AS n FROM videos WHERE gps_status IS NOT NULL AND gps_status != 'NO_GPS'").fetchone()["n"])
            n_vid = int(conn.execute("SELECT COUNT(*) AS n FROM videos").fetchone()["n"])
        gps_cov = round(100.0 * gps_n / max(1, n_vid), 2)

        with mem.connect() as conn:
            hours_row = conn.execute("SELECT SUM(duration) AS s FROM videos").fetchone()
        raw_hours = float(hours_row["s"] or 0) / 3600.0

        final_dur = (qc.get("media") or {}).get("checks", {}).get("duration_sec")
        mvp_pass = (
            final_path.is_file()
            and bool((qc.get("media") or {}).get("ok"))
            and len(scenes) > 0
            and bool(route.get("segments"))
        )
        geo_thin = (route.get("gps_status") == NO_GPS) and (len(pois) == 0)
        if mvp_pass and not failed_modules and not geo_thin:
            verdict = "PASS"
        else:
            verdict = "WARNING"

        bottlenecks = []
        if route.get("gps_status") == NO_GPS:
            bottlenecks.append("NO_GPS on DJI masters — POI/route labels stay UNKNOWN unless OCR/path hits")
        if not caps.get("NVIDIA_GPU"):
            bottlenecks.append("Apple Silicon: no LFG / heavy VLM")
        if (edit.get("median_shot_sec") or 0) < 30:
            bottlenecks.append("median shot under 30s — tighten coalescing next")
        bottlenecks.append("4K stream-copy concat is the long-render path; full re-encode is slow")

        report.update({
            "finished_at": _utc(),
            "DRIVING_V3_MVP": verdict,
            "scan": scan_res,
            "analyze": ana_res,
            "selected": {
                "route_candidate_id": best.get("route_candidate_id"),
                "route_name": best.get("route_name"),
                "source_path": str(path),
                "why": best.get("why_now"),
            },
            "RAW HOURS SCANNED": round(raw_hours, 3),
            "VIDEOS ANALYZED": int((ana_res or {}).get("analyzed") or 0) + int((ana_res or {}).get("skipped") or 0),
            "SCENES CREATED": counts.get("scenes"),
            "GPS COVERAGE": f"{gps_cov}% videos with non-NO_GPS ({gps_n}/{n_vid})",
            "ROUTES FOUND": counts.get("routes"),
            "POI FOUND": len(pois),
            "SELECTED ROUTE": best.get("route_name"),
            "SOURCE DURATION": best.get("source_duration"),
            "USABLE DURATION": best.get("usable_duration"),
            "FINAL DURATION": final_dur,
            "NUMBER OF EDITS": edit.get("n_edits"),
            "MEDIAN SHOT LENGTH": edit.get("median_shot_sec"),
            "NARRATION COUNT": script.get("count"),
            "QC RESULT": qc.get("status"),
            "FAILED MODULES": failed_modules,
            "FALLBACKS USED": fallbacks + ["lfg_stub", "vlm_disabled", f"tts_{tts.get('status')}"],
            "CURRENT BOTTLENECKS": bottlenecks,
            "retrieval_demo_keys": list(retrieval_demo.keys()),
            "map": map_res,
            "render": {k: render_res.get(k) for k in ("ok", "path", "music", "n_parts", "fallback")},
        })
        manifest = {
            "PRODUCTION_LINEAGE_ID": lineage_id,
            "run_id": run_id,
            "final_video": str(final_path),
            "edit_plan": str(out_dir / "edit_plan.json"),
            "scenes": str(out_dir / "scene_manifest.json"),
            "route": str(out_dir / "route_timeline.json"),
            "poi": str(out_dir / "poi_manifest.json"),
            "source_raw": str(path),
            "source_fingerprint": before,
            "created_at": _utc(),
        }
        _dump(out_dir / "production_manifest.json", manifest)
        _write_mvp_report(out_dir / "MVP_REPORT.md", report, verdict)
        mem.finish_run(run_id, status=verdict, error=None, payload=report)
        report["output_dir"] = str(out_dir)
        report["final"] = str(final_path)
        return report
    except Exception as exc:
        report["DRIVING_V3_MVP"] = "WARNING"
        report["error"] = repr(exc)
        report["FAILED MODULES"] = failed_modules
        report["FALLBACKS USED"] = fallbacks
        report["finished_at"] = _utc()
        try:
            _write_mvp_report(out_dir / "MVP_REPORT.md", report, "WARNING")
        except Exception:
            pass
        mem.finish_run(run_id, status="ERROR", error=repr(exc), payload=report)
        return report


def _write_mvp_report(path: Path, report: dict[str, Any], verdict: str) -> None:
    keys = [
        "RAW HOURS SCANNED", "VIDEOS ANALYZED", "SCENES CREATED", "GPS COVERAGE",
        "ROUTES FOUND", "POI FOUND", "SELECTED ROUTE", "SOURCE DURATION",
        "USABLE DURATION", "FINAL DURATION", "NUMBER OF EDITS", "MEDIAN SHOT LENGTH",
        "NARRATION COUNT", "QC RESULT",
    ]
    lines = [
        "# Driving V3 MVP Report",
        "",
        f"**DRIVING_V3_MVP = {verdict}**",
        "",
        f"- run_id: {report.get('run_id')}",
        f"- PRODUCTION_LINEAGE_ID: {report.get('PRODUCTION_LINEAGE_ID')}",
        f"- started_at: {report.get('started_at')}",
        f"- finished_at: {report.get('finished_at')}",
        "",
        "## Metrics",
        "",
    ]
    for k in keys:
        lines.append(f"- **{k}**: {report.get(k)}")
    lines += [
        "",
        "## Selected",
        "",
        json.dumps(report.get("selected") or {}, indent=2, ensure_ascii=False),
        "",
        "## Failed modules",
        "",
        json.dumps(report.get("FAILED MODULES") or [], indent=2),
        "",
        "## Fallbacks used",
        "",
        json.dumps(report.get("FALLBACKS USED") or [], indent=2),
        "",
        "## Current bottlenecks",
        "",
    ]
    for b in report.get("CURRENT BOTTLENECKS") or []:
        lines.append(f"- {b}")
    if verdict != "PASS":
        lines += [
            "",
            "## WHAT WORKS / WHAT FAILED",
            "",
            f"- error: {report.get('error')}",
            "- This report does **not** claim READY.",
        ]
    lines += [
        "",
        "## LFG",
        "",
        json.dumps(report.get("lfg") or {}, indent=2)[:2000],
        "",
        "## Compute",
        "",
        json.dumps(report.get("compute") or {}, indent=2),
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def status_payload(mem: DrivingMemory | None = None) -> dict[str, Any]:
    mem = mem or DrivingMemory()
    return {"counts": mem.counts(), "compute": detect_caps(), "lfg": lfg_availability()}
