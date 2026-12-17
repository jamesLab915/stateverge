#!/usr/bin/env python3
"""Video Training Agent v1 — hands-off ingest → train → eval → promote.

Never uploads or publishes. Owns editor ranker + clip_window + driving_value retrain.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_REPO = _HERE.parents[1]
_SRC = _REPO / "src"
for p in (_SRC, _HERE, _REPO / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def _repo() -> Path:
    return _REPO


def _load_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def load_cfg(repo: Path | None = None) -> dict[str, Any]:
    root = repo or _repo()
    path = root / "config" / "video_training_agent_v1.json"
    cfg = _load_json(path)
    if not cfg:
        cfg = {"version": "video_training_agent_v1", "paths": {}}
    return cfg


def _resolve(repo: Path, rel: str | Path) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else repo / p


def status_path(cfg: dict[str, Any], repo: Path | None = None) -> Path:
    root = repo or _repo()
    rel = ((cfg.get("paths") or {}).get("status") or "data/video_training/status.json")
    return _resolve(root, rel)


def write_status(payload: dict[str, Any], cfg: dict[str, Any], repo: Path | None = None) -> Path:
    root = repo or _repo()
    path = status_path(cfg, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    reports = _resolve(root, ((cfg.get("paths") or {}).get("reports_dir") or "data/video_training/reports"))
    reports.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    (reports / f"run_{stamp}.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def training_ran_today(cfg: dict[str, Any] | None = None, repo: Path | None = None) -> bool:
    root = repo or _repo()
    cfg = cfg or load_cfg(root)
    st = _load_json(status_path(cfg, root))
    at = str(st.get("last_success_at") or st.get("at") or "")
    if not at or not st.get("ok"):
        return False
    try:
        ts = datetime.fromisoformat(at.replace("Z", "+00:00"))
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return ts.astimezone(timezone.utc).date() == datetime.now(timezone.utc).date()
    except Exception:
        return False


def _ingest_inbox_csv(repo: Path) -> dict[str, Any]:
    from edit_outcome_ingest import ingest_csv

    inbox = repo / "data" / "edit_agent" / "inbox"
    n = 0
    label_counts: dict[str, int] = {}
    if not inbox.is_dir():
        return {"n_csv": 0, "label_counts": {}}
    processed = inbox / "processed"
    processed.mkdir(parents=True, exist_ok=True)
    for csv in sorted(inbox.glob("*.csv")):
        r = ingest_csv(csv, repo=repo)
        n += 1
        for k, v in (r.get("label_counts") or {}).items():
            label_counts[k] = label_counts.get(k, 0) + int(v or 0)
        csv.rename(processed / f"{csv.name}.{datetime.now().strftime('%Y%m%d_%H%M%S')}")
        _log(f"ingested CSV {csv.name}")
    return {"n_csv": n, "label_counts": label_counts}


def _analytics_to_outcomes(repo: Path, cfg: dict[str, Any]) -> dict[str, Any]:
    """Pull YouTube analytics into autonomous DB, then map views → edit outcomes."""
    from edit_decision_ledger import index_by_video_id, load_agent_cfg
    from edit_outcome_ingest import label_row, sync_driving_value_labels, write_outcomes
    from stateverge.autonomous.config import load_config, resolve_path
    from stateverge.autonomous.db import AutonomousDB
    from stateverge.autonomous.youtube_analytics import backfill_channel_history

    an = cfg.get("analytics") or {}
    out: dict[str, Any] = {"enabled": bool(an.get("enabled", True))}
    if not an.get("enabled", True):
        return out

    auto_cfg = load_config()
    db_path = resolve_path(auto_cfg.get("db_path") or "data/autonomous/stateverge_autonomous.db")
    db = AutonomousDB(db_path)
    try:
        backfill = backfill_channel_history(db, max_videos=int(an.get("max_videos") or 120))
        out["backfill"] = {
            "ok": bool(backfill.get("ok")),
            "videos_imported": backfill.get("videos_imported"),
            "analytics_api": (backfill.get("analytics_api") or {}).get("status"),
            "error": backfill.get("error"),
        }
        _log(f"analytics backfill: ok={backfill.get('ok')} n={backfill.get('videos_imported')}")
    except Exception as exc:
        out["backfill"] = {"ok": False, "error": repr(exc)}
        _log(f"WARN: analytics backfill failed: {exc}")
        return out

    # Latest snapshot per video from autonomous DB
    rows_sql = """
        SELECT youtube_video_id, views, ctr, retention, raw_json, window
        FROM analytics_snapshots
        ORDER BY id DESC
    """
    latest: dict[str, dict[str, Any]] = {}
    with db.connect() as conn:
        for r in conn.execute(rows_sql).fetchall():
            vid = str(r["youtube_video_id"] or "")
            if not vid or vid in latest:
                continue
            raw = {}
            try:
                raw = json.loads(r["raw_json"] or "{}")
            except json.JSONDecodeError:
                raw = {}
            latest[vid] = {
                "video_id": vid,
                "title": (raw.get("title") if isinstance(raw, dict) else None) or "",
                "ctr": r["ctr"],
                "retention": r["retention"],
                "views_7d": int(r["views"] or 0) if r["views"] is not None else None,
                "window": r["window"],
            }

    el_cfg = load_agent_cfg(repo)
    thresholds = el_cfg.get("outcome_thresholds") or {}
    # Extend views-only thresholds from video training config
    good = dict(thresholds.get("good") or {})
    bad = dict(thresholds.get("bad") or {})
    good.setdefault("views_7d_min", int(an.get("views_good_min") or 80))
    bad.setdefault("views_7d_max", int(an.get("views_bad_max") or 25))
    thresholds = {**thresholds, "good": good, "bad": bad}

    by_vid = index_by_video_id(repo)
    outcomes: list[dict[str, Any]] = []
    for vid, row in latest.items():
        # Data API often lacks CTR/retention — label_row still works on views alone
        # (needs 2 bad/good hits). Boost with views-only rule when metrics UNAVAILABLE.
        ctr = row.get("ctr")
        ret = row.get("retention")
        if ctr in (None, "UNAVAILABLE"):
            row = {**row, "ctr": None}
        if ret in (None, "UNAVAILABLE"):
            row = {**row, "retention": None}

        label = label_row(row, thresholds)
        views = row.get("views_7d")
        if label == "meh" and views is not None:
            if views >= int(good.get("views_7d_min") or 80):
                label = "good"
            elif views <= int(bad.get("views_7d_max") or 25):
                label = "bad"

        dec = by_vid.get(vid)
        outcomes.append(
            {
                **row,
                "label": label,
                "ingested_at": _utc(),
                "source": "autonomous_analytics",
                "matched_decision_id": (dec or {}).get("decision_id"),
                "source_path": (dec or {}).get("source_path"),
                "sku": (dec or {}).get("sku"),
            }
        )

    if outcomes:
        write_outcomes(outcomes, repo=repo, cfg=el_cfg)
        sync_driving_value_labels(outcomes, repo=repo, cfg=el_cfg)

    out["n_outcomes"] = len(outcomes)
    out["label_counts"] = {
        "good": sum(1 for o in outcomes if o["label"] == "good"),
        "meh": sum(1 for o in outcomes if o["label"] == "meh"),
        "bad": sum(1 for o in outcomes if o["label"] == "bad"),
    }
    return out


def _train_editor(repo: Path, cfg: dict[str, Any]) -> dict[str, Any]:
    from stateverge.training.evaluate_editor import evaluate_editor, load_production, promote_candidate
    from stateverge.training.train_editor_ranker import train_editor_ranker

    paths = cfg.get("paths") or {}
    er_cfg = cfg.get("editor_ranker") or {}
    models_dir = _resolve(repo, paths.get("models_dir") or "data/video_training/models")
    models_dir.mkdir(parents=True, exist_ok=True)
    dataset = _resolve(repo, paths.get("dataset") or "data/video_training/datasets/editor_preference_latest.json")
    candidate = _resolve(repo, paths.get("candidate_model") or "data/video_training/models/editor_ranker_candidate.json")
    production_model = _resolve(repo, paths.get("production_model") or "data/video_training/models/editor_ranker_production.json")
    pointer = _resolve(repo, paths.get("production_pointer") or "data/video_training/models/production.json")
    backup_dir = _resolve(repo, paths.get("backup_dir") or "data/video_training/models/backups")

    # also export via editor_dataset for audit compatibility
    try:
        from stateverge.training.editor_dataset import export_dataset

        export_dataset(dataset)
    except Exception as exc:
        _log(f"WARN: editor_dataset export: {exc}")

    result = train_editor_ranker(
        dataset_path=str(dataset),
        out_dir=str(models_dir),
        min_train_rows=int(er_cfg.get("min_train_rows") or 40),
        holdout_ratio=float(er_cfg.get("holdout_ratio") or 0.2),
        seed=int(er_cfg.get("seed") or 42),
    )
    # ensure candidate path matches config name
    src_cand = Path(str(result.get("candidate_path") or models_dir / "editor_ranker_candidate.json"))
    if src_cand.is_file() and src_cand.resolve() != candidate.resolve():
        shutil.copy2(src_cand, candidate)
        result["candidate_path"] = str(candidate)

    prod = load_production(pointer)
    prod_model = prod.get("model") or {}
    prod_metrics = (prod_model.get("metrics") or {}) if isinstance(prod_model, dict) else {}
    cand_metrics = result.get("metrics") or {}
    # Promote gate uses binary KEEP vs REMOVE accuracy (more stable than 3-way)
    cand_gate = float(cand_metrics.get("holdout_binary_keep_acc") or cand_metrics.get("holdout_accuracy") or 0)
    prod_gate = float(prod_metrics.get("holdout_binary_keep_acc") or prod_metrics.get("holdout_accuracy") or 0)

    eval_res = evaluate_editor(
        production_version=str((prod.get("pointer") or {}).get("version") or "none"),
        candidate_version=str(result.get("ranker_version") or "candidate"),
        metrics={
            "holdout_accuracy": cand_metrics.get("holdout_accuracy"),
            "holdout_binary_keep_acc": cand_metrics.get("holdout_binary_keep_acc"),
            "candidate_holdout_accuracy": cand_gate,
            "production_holdout_accuracy": prod_gate,
            "production_binary_keep_acc": prod_gate,
        },
        allow_auto_promote=bool(er_cfg.get("allow_auto_promote", True)),
        min_accuracy_delta=float(er_cfg.get("min_accuracy_delta") or 0.005),
        min_holdout_accuracy=float(er_cfg.get("min_holdout_accuracy") or 0.55),
    )

    promoted = False
    promote_info: dict[str, Any] = {"skipped": True}
    if result.get("ok") and eval_res.get("promotion_allowed") and candidate.is_file():
        promote_info = promote_candidate(
            candidate_path=candidate,
            production_model_path=production_model,
            production_pointer_path=pointer,
            backup_dir=backup_dir,
        )
        promoted = bool(promote_info.get("ok"))
        _log(f"editor promote: {promoted} version={result.get('ranker_version')}")
    elif result.get("status") == "keep_base_underpowered":
        _log(f"editor ranker underpowered n={result.get('n_samples')}")
    else:
        _log(
            f"editor ranker fitted; promote={eval_res.get('promotion_allowed')} "
            f"binary={cand_metrics.get('holdout_binary_keep_acc')} "
            f"holdout3={cand_metrics.get('holdout_accuracy')}"
        )

    # First successful fit with no production yet → seed production when binary gate passes
    if (
        result.get("ok")
        and not promoted
        and not production_model.is_file()
        and bool(er_cfg.get("allow_auto_promote", True))
        and candidate.is_file()
        and cand_gate >= float(er_cfg.get("min_holdout_accuracy") or 0.55)
    ):
        promote_info = promote_candidate(
            candidate_path=candidate,
            production_model_path=production_model,
            production_pointer_path=pointer,
            backup_dir=backup_dir,
        )
        promoted = bool(promote_info.get("ok"))
        _log(f"editor seed production: {promoted}")

    return {
        "train": {
            "ok": bool(result.get("ok")),
            "status": result.get("status"),
            "ranker_version": result.get("ranker_version"),
            "n_samples": result.get("n_samples") or result.get("n_train"),
            "metrics": cand_metrics,
            "error_code": result.get("error_code"),
        },
        "eval": eval_res,
        "promoted": promoted,
        "promote": promote_info,
        "candidate_path": str(candidate),
        "production_pointer": str(pointer),
    }


def _train_clip_and_driving(repo: Path, cfg: dict[str, Any]) -> dict[str, Any]:
    import subprocess

    from clip_window_ranker import load_model, save_model, train_clip_window_model
    from edit_decision_ledger import iter_decisions
    from edit_outcome_ingest import load_outcomes

    out: dict[str, Any] = {}
    py = repo / ".venv" / "bin" / "python3"
    exe = str(py) if py.is_file() else sys.executable

    if (cfg.get("clip_window") or {}).get("run_train", True):
        outcomes = load_outcomes(repo)
        decisions = iter_decisions(repo)
        prev = load_model(repo)
        model = train_clip_window_model(outcomes, decisions, repo=repo)
        save_model(model, repo)
        out["clip_window"] = {
            "status": model.get("status"),
            "n_train": model.get("n_train"),
            "n_outcomes": len(outcomes),
            "n_decisions": len(decisions),
            "had_previous": bool(prev),
        }
        _log(f"clip_window: {model.get('status')} n_train={model.get('n_train')}")

    if (cfg.get("driving_value") or {}).get("run_train", True):
        dv = _HERE / "driving_value_engine_v1.py"
        features = repo / "data" / "driving_value" / "features.jsonl"
        prefer = bool((cfg.get("driving_value") or {}).get("prefer_incremental", True))
        if prefer and features.is_file():
            cmds = [
                [exe, str(dv), "train"],
                [exe, str(dv), "score"],
                [exe, str(dv), "eval"],
                [exe, str(dv), "export"],
            ]
        else:
            cmds = [[exe, str(dv), "all", "--no-frames"]]
        rc = 0
        ran = []
        for cmd in cmds:
            _log("driving_value: " + " ".join(cmd[-2:]))
            r = subprocess.run(cmd, cwd=str(repo))
            ran.append({"cmd": cmd[-1], "rc": r.returncode})
            if r.returncode != 0:
                rc = r.returncode
                break
        out["driving_value"] = {"ok": rc == 0, "rc": rc, "steps": ran}
    return out


def run_cycle(*, dry_run: bool = False, skip_analytics: bool = False) -> dict[str, Any]:
    repo = _repo()
    cfg = load_cfg(repo)
    assert cfg.get("forbid_upload", True), "upload forbidden"
    assert cfg.get("forbid_publish", True), "publish forbidden"

    report: dict[str, Any] = {
        "schema": "video_training_status_v1",
        "version": cfg.get("version") or "video_training_agent_v1",
        "ok": False,
        "dry_run": dry_run,
        "forbid_upload": True,
        "forbid_publish": True,
        "steps": {},
        "started_at": _utc(),
    }

    if dry_run:
        report["steps"]["note"] = "dry_run_no_mutations"
        report["ok"] = True
        report["at"] = _utc()
        write_status(report, cfg, repo)
        return report

    # 1) ingest
    try:
        report["steps"]["inbox_csv"] = _ingest_inbox_csv(repo)
    except Exception as exc:
        report["steps"]["inbox_csv"] = {"ok": False, "error": repr(exc)}
        _log(f"WARN: inbox ingest: {exc}")

    if not skip_analytics:
        try:
            report["steps"]["analytics"] = _analytics_to_outcomes(repo, cfg)
        except Exception as exc:
            report["steps"]["analytics"] = {"ok": False, "error": repr(exc)}
            _log(f"WARN: analytics→outcomes: {exc}")
    else:
        report["steps"]["analytics"] = {"skipped": True}

    # 2) editor ranker
    try:
        report["steps"]["editor_ranker"] = _train_editor(repo, cfg)
    except Exception as exc:
        report["steps"]["editor_ranker"] = {"ok": False, "error": repr(exc)}
        _log(f"ERROR: editor train: {exc}")

    # 3) clip_window + driving_value
    try:
        report["steps"]["value_models"] = _train_clip_and_driving(repo, cfg)
    except Exception as exc:
        report["steps"]["value_models"] = {"ok": False, "error": repr(exc)}
        _log(f"ERROR: value models: {exc}")

    er = report["steps"].get("editor_ranker") or {}
    vm = report["steps"].get("value_models") or {}
    dv_ok = True
    if isinstance(vm, dict) and "driving_value" in vm:
        dv_ok = bool((vm.get("driving_value") or {}).get("ok", False))
    elif isinstance(vm, dict) and vm.get("error"):
        dv_ok = False
    er_ok = isinstance(er, dict) and not er.get("error")
    if isinstance(er, dict) and er.get("train"):
        # fitted OR underpowered both count as non-fatal for the agent cycle
        st = (er.get("train") or {}).get("status")
        er_ok = bool((er.get("train") or {}).get("ok")) or st == "keep_base_underpowered"

    report["ok"] = bool(er_ok and dv_ok)
    report["at"] = _utc()
    if report["ok"]:
        report["last_success_at"] = report["at"]
    path = write_status(report, cfg, repo)
    report["status_path"] = str(path)
    _log(f"status → {path} ok={report['ok']}")
    return report


def cmd_run(args: argparse.Namespace) -> int:
    report = run_cycle(dry_run=bool(args.dry_run), skip_analytics=bool(args.skip_analytics))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("ok") else 1


def cmd_status(args: argparse.Namespace) -> int:
    cfg = load_cfg()
    path = status_path(cfg)
    data = _load_json(path)
    data["status_path"] = str(path)
    data["ran_today"] = training_ran_today(cfg)
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0 if data else 2


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Full training cycle (no upload)")
    p_run.add_argument("--dry-run", action="store_true")
    p_run.add_argument("--skip-analytics", action="store_true", help="Skip YouTube analytics pull")
    p_run.set_defaults(func=cmd_run)

    p_st = sub.add_parser("status", help="Print last status.json")
    p_st.set_defaults(func=cmd_status)

    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
