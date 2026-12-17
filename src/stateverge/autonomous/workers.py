"""Workers wrapping existing StateVerge pipelines (no source mutation)."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from stateverge.autonomous.config import repo_root, resolve_path
from stateverge.autonomous.db import AutonomousDB
from stateverge.autonomous.experiments import apply_assignment_to_decision, maybe_assign_experiment
from stateverge.autonomous.media_probe import asset_id_for, classify_content, probe
from stateverge.autonomous.qc import qc_media
from stateverge.autonomous.strategy_brain import decide
from stateverge.autonomous.strategy_memory import StrategyMemory
from stateverge.autonomous.understanding import understand_asset

try:
    from utils.storage_roots import (
        get_output_root,
        identity_path,
        raw_inbox_dirs,
        resolve_media_path,
    )
except Exception:  # pragma: no cover
    def identity_path(path):  # type: ignore
        return Path(path)

    def resolve_media_path(path):  # type: ignore
        return Path(path)

    def raw_inbox_dirs():  # type: ignore
        return []

    def get_output_root():  # type: ignore
        return Path("/Volumes/SV_TRANSFER")

_NYC = repo_root() / "scripts" / "nyc_auto"
if str(_NYC) not in sys.path:
    sys.path.insert(0, str(_NYC))


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def worker_discover(db: AutonomousDB, cfg: dict[str, Any]) -> dict[str, Any]:
    exts = {e.lower() for e in (cfg.get("video_exts") or [".mp4", ".mov", ".m4v"])}
    prefixes = tuple(cfg.get("skip_name_prefixes") or [".", "._"])
    suffixes = tuple(x.lower() for x in (cfg.get("skip_suffixes") or [".lrf"]))
    min_bytes = int(cfg.get("min_bytes") or 0)
    limit = int(cfg.get("max_discover_per_cycle") or 40)
    recursive = bool(cfg.get("inbox_recursive", True))
    n_new = 0
    scanned = 0
    inbox = list(cfg.get("inbox_dirs") or [])
    if not inbox:
        inbox = [str(p) for p in raw_inbox_dirs()]
    for d in inbox:
        root = Path(d)
        if not root.is_dir():
            continue
        it = root.rglob("*") if recursive else root.iterdir()
        for p in it:
            if scanned >= limit * 20:
                break
            try:
                if not p.is_file():
                    continue
            except OSError:
                continue
            scanned += 1
            name = p.name
            if name.startswith(prefixes) or name.lower().endswith(suffixes):
                continue
            if p.suffix.lower() not in exts:
                continue
            try:
                sz = p.stat().st_size
            except OSError:
                continue
            if sz < min_bytes:
                continue
            physical = resolve_media_path(p)
            ident = identity_path(physical)
            aid = asset_id_for(ident)
            if db.upsert_discovered(asset_id=aid, path=str(ident), size_bytes=sz):
                n_new += 1
                if n_new >= limit:
                    break
        if n_new >= limit:
            break
    return {"new": n_new, "scanned": scanned}


def worker_geo_understand(db: AutonomousDB, cfg: dict[str, Any], *, limit: int = 5) -> dict[str, Any]:
    """Non-blocking geo layer. Failures → geo_status UNKNOWN; pipeline continues."""
    try:
        from stateverge.geo.pipeline import process_asset
    except Exception as exc:
        return {"geo": 0, "error": repr(exc), "degraded": True}

    n_ok = n_fail = n_skip = 0
    # Prefer freshly discovered / analyzed without geo yet
    rows = db.list_by_status("DISCOVERED", limit=limit) + db.list_by_status("ANALYZED", limit=limit)
    seen: set[str] = set()
    for row in rows:
        aid = row["asset_id"]
        if aid in seen:
            continue
        seen.add(aid)
        path = resolve_media_path(Path(row["path"]))
        try:
            out = process_asset(path, force=False, dry_run=False, enable_ocr=False, sample=False)
            # metadata/path-only in autonomous cycle (fast); full OCR via geo-backfill
            if out.get("skipped"):
                n_skip += 1
            elif out.get("ok"):
                n_ok += 1
                # merge geo summary into autonomous meta without changing status
                try:
                    meta = json.loads(row.get("meta_json") or "{}")
                except Exception:
                    meta = {}
                meta["geo"] = {
                    "geo_status": out.get("geo_status"),
                    "summary": out.get("summary"),
                    "confidence": out.get("confidence"),
                    "sidecar": out.get("sidecar"),
                    "at": _utc(),
                }
                # update meta only if still same status
                cur = db.get(aid)
                if cur and cur.get("status") == row.get("status"):
                    db.transition(aid, cur["status"], fields={"meta_json": json.dumps(meta)})
            else:
                n_fail += 1
                try:
                    meta = json.loads(row.get("meta_json") or "{}")
                except Exception:
                    meta = {}
                meta["geo"] = {"geo_status": "UNKNOWN", "error": out.get("error"), "at": _utc()}
                cur = db.get(aid)
                if cur:
                    db.transition(aid, cur["status"], fields={"meta_json": json.dumps(meta)})
        except Exception as exc:
            n_fail += 1
            db.event("geo_understand_error", repr(exc), asset_id=aid)
    return {"geo_ok": n_ok, "geo_fail": n_fail, "geo_skip": n_skip}


def worker_ingest_analyze(db: AutonomousDB, cfg: dict[str, Any], *, limit: int = 10) -> dict[str, Any]:
    done = 0
    for row in db.list_by_status("DISCOVERED", limit=limit):
        aid = row["asset_id"]
        path = resolve_media_path(Path(row["path"]))
        db.transition(aid, "INGESTED")
        db.transition(aid, "ANALYZING")
        pr = probe(path)
        if not pr.get("probe_ok"):
            db.transition(aid, "ERROR", error=str(pr.get("error") or "probe_failed"))
            continue
        cc = classify_content(pr, path)
        understanding = understand_asset(path, pr)
        # attach existing geo sidecar if present (non-blocking)
        geo_summary = None
        try:
            from stateverge.geo.db import GeoDB
            from stateverge.autonomous.config import repo_root as _rr

            gdb = GeoDB(_rr() / "data" / "geo" / "db" / "geo_index.sqlite")
            grow = gdb.get_asset(aid)
            if grow:
                geo_summary = {
                    "geo_status": grow.get("geo_status"),
                    "confidence": grow.get("confidence"),
                    "sidecar_path": grow.get("sidecar_path"),
                }
        except Exception:
            geo_summary = None
        db.transition(
            aid,
            "ANALYZED",
            fields={
                "duration_sec": pr.get("duration_sec"),
                "fps": pr.get("fps"),
                "width": pr.get("width"),
                "height": pr.get("height"),
                "codec": pr.get("codec"),
                "size_bytes": pr.get("size_bytes"),
                "content_class": cc,
                "meta_json": json.dumps(
                    {
                        "hints": pr.get("hints"),
                        "understanding": understanding,
                        "geo": geo_summary,
                        "probed_at": _utc(),
                    }
                ),
            },
        )
        done += 1
    return {"analyzed": done}


def worker_score_decide(
    db: AutonomousDB,
    cfg: dict[str, Any],
    memory: StrategyMemory,
    *,
    limit: int = 10,
) -> dict[str, Any]:
    strategy = memory.load()
    selected = rejected = 0
    for row in db.list_by_status("ANALYZED", limit=limit) + db.list_by_status("VALUE_SCORED", limit=limit):
        aid = row["asset_id"]
        path = resolve_media_path(Path(row["path"]))
        pr = probe(path)
        # mark scored
        if row["status"] == "ANALYZED":
            db.transition(aid, "VALUE_SCORED", fields={"content_class": classify_content(pr, path)})
            row = db.get(aid) or row
        decision = decide(asset=row, probe_row=pr, strategy=strategy)
        assignment = None
        if decision["action"] == "MAKE":
            assignment = maybe_assign_experiment(
                memory=memory,
                content_class=str(decision.get("content_class") or ""),
                strategy=strategy,
            )
            decision = apply_assignment_to_decision(decision, assignment)
        # preserve prior understanding
        prev_meta: dict[str, Any] = {}
        try:
            prev_meta = json.loads(row.get("meta_json") or "{}")
        except Exception:
            pass
        fields = {
            "content_class": decision["content_class"],
            "production_type": decision["production_type"],
            "value_score": decision["value_score"],
            "strategy_version": decision.get("strategy_version"),
            "experiment_id": decision.get("experiment_id"),
            "meta_json": json.dumps(
                {
                    **prev_meta,
                    "decision": decision,
                    "experiment": assignment,
                    "at": _utc(),
                }
            ),
        }
        if decision["action"] == "MAKE":
            db.transition(aid, "SELECTED", fields=fields)
            selected += 1
        else:
            db.transition(aid, "REJECTED", fields=fields)
            rejected += 1
    return {"selected": selected, "rejected": rejected}


def worker_plan(db: AutonomousDB, cfg: dict[str, Any], memory: StrategyMemory, *, limit: int = 5) -> dict[str, Any]:
    from davinci_studio_adapter import build_edit_plan, write_edit_plan, plan_to_studio_args

    strategy = memory.load()
    n = 0
    for row in db.list_by_status("SELECTED", limit=limit):
        aid = row["asset_id"]
        path = resolve_media_path(Path(row["path"]))
        meta = {}
        try:
            meta = json.loads(row.get("meta_json") or "{}")
        except Exception:
            meta = {}
        decision = (meta.get("decision") or {})
        content_class = str(row.get("content_class") or decision.get("content_class") or "manhattan_drive")
        production_type = str(row.get("production_type") or decision.get("production_type") or "long")
        plan = build_edit_plan(
            source_path=path,
            content_class=content_class,
            production_type=production_type,
            strategy_version=str(strategy.get("strategy_version") or ""),
            pick_score=float(row.get("value_score") or 0) or None,
            duration_sec=float(row.get("duration_sec") or 0) or None,
            why=str((decision.get("decision") or {}).get("why_make_this_video") or decision.get("why_make_this_video") or ""),
            output_name=f"nyc_{content_class}_{aid}",
        )
        # merge brain fields
        plan["mode"] = decision.get("mode") or plan.get("mode")
        plan["decision"] = decision.get("decision") or plan.get("decision")
        plan_path = write_edit_plan(plan, repo=repo_root())
        mapped = plan_to_studio_args(plan)
        cmd_path = Path(plan_path).parent / "studio_command.json"
        cmd_path.write_text(json.dumps(mapped, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        db.transition(
            aid,
            "EDIT_PLANNED",
            fields={
                "edit_plan_path": str(plan_path),
                "meta_json": json.dumps({**meta, "studio_command": mapped, "planned_at": _utc()}),
            },
        )
        n += 1
    return {"planned": n}


def _ffmpeg_derived_clip(source: Path, dest: Path, *, max_sec: float = 45.0) -> bool:
    """Create a short derived MP4 (VideoToolbox). Never writes over source."""
    import subprocess
    import shutil

    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.resolve() == source.resolve():
        return False
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-ss", "0", "-t", str(max_sec), "-i", str(source),
        "-map", "0:v:0", "-map", "0:a:0?",
        "-c:v", "h264_videotoolbox", "-b:v", "4M",
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart",
        str(dest),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if r.returncode != 0 or not dest.is_file():
        # software fallback
        cmd2 = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", "0", "-t", str(max_sec), "-i", str(source),
            "-map", "0:v:0", "-map", "0:a:0?",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart",
            str(dest),
        ]
        r2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=300)
        return r2.returncode == 0 and dest.is_file()
    return True


def worker_render(db: AutonomousDB, cfg: dict[str, Any], *, limit: int = 2) -> dict[str, Any]:
    """SAFE default: derived FFmpeg clip or source ref; DaVinci only if SV_AUTONOMOUS_RENDER=1."""
    allow_real = os.environ.get(str((cfg.get("render") or {}).get("require_env_for_real_render") or "SV_AUTONOMOUS_RENDER")) == "1"
    ffmpeg_fallback = bool((cfg.get("render") or {}).get("fallback_ffmpeg_long", True))
    # Prefer derived clip in SAFE so QC validates a non-source artifact
    prefer_derived = os.environ.get("SV_AUTONOMOUS_FFMPEG_FALLBACK", "1") == "1" and ffmpeg_fallback
    n = 0
    for row in db.list_by_status("EDIT_PLANNED", limit=limit):
        aid = row["asset_id"]
        db.transition(aid, "EDITING")
        meta = {}
        try:
            meta = json.loads(row.get("meta_json") or "{}")
        except Exception:
            pass
        mapped = meta.get("studio_command") or {}
        render_path = None
        if allow_real and mapped.get("command"):
            import subprocess

            cmd = list(mapped["command"])
            r = subprocess.run(cmd, cwd=str(repo_root()), capture_output=True, text=True)
            if r.returncode != 0:
                db.transition(aid, "ERROR", error=f"render_failed:{r.returncode}")
                continue
            out_name = mapped.get("output_name") or aid
            cand = get_output_root() / "ready_to_upload" / "finished_for_youtube" / f"{out_name}.mp4"
            if cand.is_file():
                render_path = str(cand)
            meta["render_mode"] = "davinci_folder_studio"
        elif prefer_derived:
            src = resolve_media_path(Path(str(row["path"])))
            dest = repo_root() / "data" / "autonomous" / "renders" / f"{aid}_preview.mp4"
            ok = _ffmpeg_derived_clip(src, dest, max_sec=45.0)
            if ok:
                render_path = str(dest)
                meta["render_mode"] = "ffmpeg_derived_preview"
                meta["studio_command_str"] = mapped.get("command_str")
                meta["note"] = "Derived preview for QC/pipeline; full Studio encode requires SV_AUTONOMOUS_RENDER=1"
            else:
                render_path = str(resolve_media_path(Path(str(row["path"]))))
                meta["render_mode"] = "safe_source_reference_after_ffmpeg_fail"
        else:
            render_path = str(resolve_media_path(Path(str(row["path"]))))
            meta["render_mode"] = "safe_source_reference"
            meta["studio_command_str"] = mapped.get("command_str")
        db.transition(
            aid,
            "RENDERED",
            fields={
                "render_path": render_path,
                "meta_json": json.dumps({**meta, "rendered_at": _utc(), "real_render": allow_real}),
            },
        )
        n += 1
    return {"rendered": n, "real_render": allow_real, "ffmpeg_fallback": prefer_derived}


def worker_qc(db: AutonomousDB, cfg: dict[str, Any], *, limit: int = 5) -> dict[str, Any]:
    passed = failed = 0
    for row in db.list_by_status("RENDERED", limit=limit):
        aid = row["asset_id"]
        rp = resolve_media_path(Path(str(row.get("render_path") or row["path"])))
        report = qc_media(rp)
        reports = resolve_path((cfg.get("paths") or {}).get("reports") or "data/autonomous/reports", repo_root())
        reports.mkdir(parents=True, exist_ok=True)
        (reports / f"{aid}_qc.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if report.get("ok"):
            db.transition(aid, "QC_PASSED", fields={"quality_score": 80.0 if report.get("ok") else 20.0})
            passed += 1
        else:
            db.transition(aid, "QC_FAILED", error=";".join(report.get("failures") or ["qc_failed"]))
            failed += 1
    return {"passed": passed, "failed": failed}


def worker_metadata(db: AutonomousDB, cfg: dict[str, Any], memory: StrategyMemory, *, limit: int = 5) -> dict[str, Any]:
    strategy = memory.load()
    n = 0
    for row in db.list_by_status("QC_PASSED", limit=limit):
        aid = row["asset_id"]
        cc = row.get("content_class") or "manhattan_drive"
        meta: dict[str, Any] = {}
        try:
            meta = json.loads(row.get("meta_json") or "{}")
        except Exception:
            pass
        decision = meta.get("decision") or {}
        title_family = decision.get("title_family") or strategy.get("title_family") or "LOCATION_FIRST"
        understanding = meta.get("understanding") or {}
        locs = [x.get("label") for x in (understanding.get("locations") or []) if (x.get("confidence") or 0) >= 0.55]
        roads = [x.get("label") for x in (understanding.get("roads") or []) if (x.get("confidence") or 0) >= 0.55]
        place = locs[0] if locs else (roads[0] if roads else None)

        if title_family == "ATMOSPHERE_FIRST":
            title = f"Relaxing NYC Drive — {cc.replace('_', ' ')}"
        elif title_family == "ROUTE_FIRST" and roads:
            title = f"{' → '.join(roads[:3])} | NYC Drive"
        elif title_family == "TIME_FIRST":
            tod = (understanding.get("time_of_day") or [{}])
            tlabel = tod[0].get("label") if tod else "city"
            title = f"NYC {str(tlabel).replace('_', ' ').title()} Drive | Real Streets"
        elif place:
            title = f"{place} Drive | NYC Real Streets"
        else:
            title = f"NYC {cc.replace('_', ' ').title()} Drive | Real Streets"

        route_lines = []
        if roads:
            route_lines.append("Roads: " + ", ".join(roads[:8]))
        if locs:
            route_lines.append("Locations: " + ", ".join(locs[:8]))
        if understanding.get("low_confidence"):
            route_lines.append("(Location inferred with low confidence — not claimed as GPS truth.)")

        chapters = [{"start": 0, "title": "Start"}]
        dur = float(row.get("duration_sec") or 0)
        if dur >= 600:
            chapters.append({"start": int(dur // 3), "title": "Mid route"})
            chapters.append({"start": int(2 * dur // 3), "title": "Continue"})

        desc = (
            f"Real New York City driving footage ({cc}).\n"
            + ("\n".join(route_lines) + "\n" if route_lines else "")
            + f"\nStrategy: {strategy.get('strategy_version')}\n"
            f"Asset: {aid}\n"
            f"Experiment: {row.get('experiment_id') or 'none'}\n\n"
            f"#NYC #Driving #NewYork"
        )
        meta["youtube_metadata"] = {
            "title": title[:100],
            "description": desc,
            "tags": ["NYC", "driving", "New York", cc] + [str(x) for x in (locs + roads)[:6]],
            "title_family": title_family,
            "thumbnail_strategy": decision.get("thumbnail_strategy") or strategy.get("thumbnail_strategy"),
            "chapters": chapters,
        }
        db.transition(aid, "METADATA_READY", fields={"meta_json": json.dumps(meta)})
        n += 1
    return {"metadata_ready": n}


def worker_recover_stuck(db: AutonomousDB, *, limit: int = 200) -> dict[str, Any]:
    """Crash recovery: EDITING without progress → EDIT_PLANNED."""
    n = 0
    for row in db.list_by_status("EDITING", limit=limit):
        try:
            db.transition(row["asset_id"], "EDIT_PLANNED", error="recovered_stuck_editing")
            n += 1
        except Exception:
            db.force_status(row["asset_id"], "EDIT_PLANNED", error="recovered_stuck_editing_force")
            n += 1
    return {"recovered_editing": n}


def worker_upload(db: AutonomousDB, cfg: dict[str, Any], *, limit: int = 1) -> dict[str, Any]:
    """PRIVATE upload with idempotency. SAFE requires SV_AUTONOMOUS_UPLOAD=1."""
    mode = str(cfg.get("mode") or "SAFE").upper()
    allow = os.environ.get("SV_AUTONOMOUS_UPLOAD") == "1" or mode in ("AUTO", "FULL_AUTO")
    if not allow:
        return {"uploaded": 0, "skipped": "upload_disabled_set_SV_AUTONOMOUS_UPLOAD=1"}
    from stateverge.autonomous.upload_closed import upload_private_once

    # hard rate: 1 upload per cycle regardless of limit arg
    _ = limit
    return upload_private_once(db, cfg)


def worker_analytics(db: AutonomousDB, cfg: dict[str, Any]) -> dict[str, Any]:
    """Backfill + collect REAL_YOUTUBE_DATA for uploaded assets."""
    from stateverge.autonomous.youtube_analytics import backfill_channel_history, collect_for_video
    from stateverge.autonomous.youtube_auth import YoutubeAuthError, auth_health

    health = auth_health()
    if not health.get("ok"):
        return {
            "ok": False,
            "publisher": health.get("publisher"),
            "attention": health.get("attention"),
            "error": health.get("error"),
        }
    out: dict[str, Any] = {"ok": True, "publisher": "ONLINE"}
    # historical backfill once if table small
    n_videos = len(db.list_youtube_videos(limit=5))
    if n_videos < 20:
        try:
            out["backfill"] = backfill_channel_history(
                db, max_videos=int((cfg.get("analytics") or {}).get("backfill_max") or 100)
            )
        except YoutubeAuthError as exc:
            return {"ok": False, "attention": "NEEDS_ACCOUNT_REAUTH" if exc.reauth_required else exc.kind, "error": exc.message}
        except Exception as exc:
            out["backfill_error"] = repr(exc)
    collected = []
    for row in db.list_by_status("ANALYTICS_PENDING", limit=10) + db.list_by_status("UPLOADED", limit=5):
        vid = row.get("youtube_video_id")
        if not vid:
            continue
        try:
            collected.append(collect_for_video(db, str(vid), asset_id=row["asset_id"]))
        except Exception as exc:
            collected.append({"ok": False, "error": repr(exc), "youtube_video_id": vid})
    out["collected"] = collected
    out["analytics_rows"] = db.analytics_count()
    return out


def worker_learn(db: AutonomousDB, cfg: dict[str, Any], memory: StrategyMemory) -> dict[str, Any]:
    """REAL_YOUTUBE_DATA learning cycle (CSV heuristics are INTERNAL only, not strategy truth)."""
    from stateverge.autonomous.learning_cycle import run_learning_cycle

    root = repo_root()
    # Optional CSV ingest remains INTERNAL_HEURISTIC (edit agent), not production strategy driver
    import subprocess

    py = root / ".venv" / "bin" / "python3"
    exe = str(py if py.is_file() else sys.executable)
    agent = root / "scripts" / "nyc_auto" / "edit_learning_agent_v1.py"
    inbox = root / "data" / "edit_agent" / "inbox"
    ingested = 0
    if inbox.is_dir():
        for csv in inbox.glob("*.csv"):
            subprocess.run([exe, str(agent), "ingest-csv", "--path", str(csv)], cwd=str(root), capture_output=True)
            ingested += 1
            dest = inbox / "processed"
            dest.mkdir(exist_ok=True)
            csv.rename(dest / f"{csv.name}.{datetime.now().strftime('%Y%m%d%H%M%S')}")

    from stateverge.autonomous.experiment_eval import evaluate_experiments

    learn = run_learning_cycle(
        db,
        memory,
        min_videos=int((cfg.get("learning") or {}).get("min_real_videos") or 8),
    )
    exp_eval = evaluate_experiments(db, memory)
    reports = resolve_path((cfg.get("paths") or {}).get("reports") or "data/autonomous/reports", root)
    reports.mkdir(parents=True, exist_ok=True)
    (reports / "learning_latest.json").write_text(
        json.dumps({**learn, "csv_ingested_internal": ingested}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    for row in db.list_by_status("ANALYTICS_PENDING", limit=50):
        try:
            db.transition(row["asset_id"], "LEARNING_PENDING")
            db.transition(row["asset_id"], "LEARNING_COMPLETE")
        except Exception:
            continue
    for row in db.list_by_status("LEARNING_PENDING", limit=50):
        try:
            db.transition(row["asset_id"], "LEARNING_COMPLETE")
        except Exception:
            continue
    return {
        "data_source": learn.get("data_source"),
        "learning_run_id": learn.get("learning_run_id"),
        "n_videos": learn.get("n_videos"),
        "strategy_bumped": learn.get("strategy_bumped"),
        "old_strategy_version": learn.get("old_strategy_version"),
        "strategy_version": learn.get("new_strategy_version"),
        "observation": learn.get("observation"),
        "experiments": exp_eval,
        "csv_ingested_internal": ingested,
    }
