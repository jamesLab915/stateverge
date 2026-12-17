#!/usr/bin/env python3
"""Edit Learning Agent v1 — outcome ingest, retrain, propose, apply, autonomous publish.

Full autonomy when ``config/agent_permissions.json`` autonomy_mode=full:
ingest → retrain → refresh queues → publish long + shorts without human review.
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
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from clip_window_ranker import (  # noqa: E402
    candidate_windows,
    load_model,
    save_model,
    score_path_from_queues,
    train_clip_window_model,
)
from edit_decision_ledger import iter_decisions, load_agent_cfg  # noqa: E402
from edit_outcome_ingest import ingest_csv, load_outcomes  # noqa: E402


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def cmd_ingest_csv(args: argparse.Namespace) -> int:
    path = Path(args.path).expanduser().resolve()
    if not path.is_file():
        _log(f"ERROR: CSV not found: {path}")
        return 2
    result = ingest_csv(path, repo=_REPO)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


def _backup_model(path: Path, backup_dir: Path) -> Path | None:
    if not path.is_file():
        return None
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = backup_dir / f"{path.stem}_{stamp}{path.suffix}"
    shutil.copy2(path, dest)
    return dest


def cmd_retrain(args: argparse.Namespace) -> int:
    cfg = load_agent_cfg(_REPO)
    outcomes = load_outcomes(_REPO)
    decisions = iter_decisions(_REPO)

    # 1) clip window model
    model = train_clip_window_model(outcomes, decisions, repo=_REPO)
    cw_rel = ((cfg.get("paths") or {}).get("clip_window_model") or "data/edit_agent/models/clip_window_v1.json")
    cw_path = Path(cw_rel) if Path(cw_rel).is_absolute() else _REPO / cw_rel
    bak_rel = ((cfg.get("paths") or {}).get("model_backup_dir") or "data/edit_agent/models/backups")
    bak_dir = Path(bak_rel) if Path(bak_rel).is_absolute() else _REPO / bak_rel
    prev = load_model(_REPO)
    _backup_model(cw_path, bak_dir)
    save_model(model, _REPO)
    _log(f"clip_window: {model.get('status')} n_train={model.get('n_train')} → {cw_path}")

    # 2) driving_value train + export (uses labels synced by ingest)
    dv = _HERE / "driving_value_engine_v1.py"
    py = _REPO / ".venv" / "bin" / "python3"
    exe = str(py) if py.is_file() else sys.executable
    import subprocess

    # train + eval + export only (catalog may be heavy; prefer score→train→export if features exist)
    features = _REPO / "data" / "driving_value" / "features.jsonl"
    if features.is_file():
        cmds = [
            [exe, str(dv), "train"],
            [exe, str(dv), "score"],
            [exe, str(dv), "eval"],
            [exe, str(dv), "export"],
        ]
    else:
        cmds = [[exe, str(dv), "all", "--no-frames"]]

    eval_before = {}
    eval_path = _REPO / "data" / "driving_value" / "eval_report.json"
    if eval_path.is_file():
        try:
            eval_before = json.loads(eval_path.read_text(encoding="utf-8"))
        except Exception:
            eval_before = {}

    rc = 0
    for cmd in cmds:
        _log("run: " + " ".join(cmd[-2:]))
        r = subprocess.run(cmd, cwd=str(_REPO))
        if r.returncode != 0:
            rc = r.returncode
            _log(f"WARN: command failed rc={rc}: {cmd}")
            break

    # rollback driving_value model if eval drops hard
    if rc == 0 and (cfg.get("retrain") or {}).get("rollback_on_eval_drop", True):
        try:
            eval_after = json.loads(eval_path.read_text(encoding="utf-8")) if eval_path.is_file() else {}
            delta_min = float((cfg.get("retrain") or {}).get("min_mean_eligible_delta") or -2.0)
            model_path = _REPO / "data" / "driving_value" / "models" / "sku_ranker_v1.json"
            for sku in ("long_ambient", "shorts_hook", "rain_night"):
                b = ((eval_before.get("by_sku") or {}).get(sku) or {}).get("mean_eligible_score")
                a = ((eval_after.get("by_sku") or {}).get(sku) or {}).get("mean_eligible_score")
                if b is not None and a is not None and (float(a) - float(b)) < delta_min:
                    _log(f"ROLLBACK {sku}: mean {b} → {a} (delta < {delta_min})")
                    # restore previous clip window too
                    if prev:
                        save_model(prev, _REPO)
                    # restore last sku ranker backup if any
                    backups = sorted(bak_dir.glob("sku_ranker_v1_*.json")) if bak_dir.is_dir() else []
                    if backups and model_path.is_file():
                        shutil.copy2(backups[-1], model_path)
                    break
            else:
                # backup successful new ranker
                if model_path.is_file():
                    _backup_model(model_path, bak_dir)
        except Exception as exc:
            _log(f"WARN: eval rollback check failed: {exc}")

    summary = {
        "ok": rc == 0,
        "clip_window": {"status": model.get("status"), "n_train": model.get("n_train")},
        "n_outcomes": len(outcomes),
        "n_decisions": len(decisions),
        "at": _utc(),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return rc


def cmd_propose_day(args: argparse.Namespace) -> int:
    cfg = load_agent_cfg(_REPO)
    day = args.date or datetime.now().strftime("%Y%m%d")
    rel = ((cfg.get("paths") or {}).get("proposals_dir") or "data/edit_agent/proposals")
    out_dir = Path(rel) if Path(rel).is_absolute() else _REPO / rel
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{day}.json"

    long_q = _REPO / "data" / "driving_value" / "recommended_long_queue.json"
    shorts_q = _REPO / "data" / "driving_value" / "recommended_shorts_queue.json"

    def _load_q(p: Path) -> list[dict[str, Any]]:
        if not p.is_file():
            return []
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            return list(data.get("items") or [])[:15]
        except Exception:
            return []

    long_items = _load_q(long_q)
    shorts_items = _load_q(shorts_q)
    short_dur = float(args.duration or ((cfg.get("clip_window") or {}).get("default_short_sec") or 15))

    shorts_proposals = []
    # Fast propose: skip heavy ffmpeg sampling (anchors + model). Full ranker used at cut time.
    for it in shorts_items[:5]:
        p = Path(str(it.get("path") or ""))
        if not p.is_file():
            continue
        wins = candidate_windows(p, short_dur, repo=_REPO, fast=True)
        best = wins[0] if wins else None
        shorts_proposals.append(
            {
                "path": str(p),
                "pick_score": it.get("score"),
                "proposed_start": (best or {}).get("start"),
                "proposed_end": (best or {}).get("end"),
                "window_score": (best or {}).get("score"),
                "window_reason": (best or {}).get("reason"),
            }
        )

    payload = {
        "date": day,
        "generated_at": _utc(),
        "youtube_integration": False,
        "note": "Human review only — agent does not upload.",
        "long": [
            {"path": it.get("path"), "score": it.get("score"), "duration_sec": it.get("duration_sec"),
             "cut": "full_source", "clean_cuts": "proposal_only_if_enabled"}
            for it in long_items[:5]
        ],
        "shorts": shorts_proposals,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _log(f"proposal → {out}")
    print(json.dumps({"ok": True, "path": str(out), "n_long": len(payload["long"]), "n_shorts": len(shorts_proposals)}, indent=2))
    return 0


def cmd_apply_queues(args: argparse.Namespace) -> int:
    """Refresh recommended_* queues via driving_value export (no upload)."""
    import subprocess

    dv = _HERE / "driving_value_engine_v1.py"
    py = _REPO / ".venv" / "bin" / "python3"
    exe = str(py) if py.is_file() else sys.executable
    r = subprocess.run([exe, str(dv), "score"], cwd=str(_REPO))
    if r.returncode != 0:
        return r.returncode
    r = subprocess.run([exe, str(dv), "export"], cwd=str(_REPO))
    print(json.dumps({"ok": r.returncode == 0, "at": _utc()}, indent=2))
    return r.returncode


def cmd_score_path(args: argparse.Namespace) -> int:
    sc = score_path_from_queues(args.path, repo=_REPO)
    print(json.dumps({"path": args.path, "score": sc}, indent=2))
    return 0


def cmd_autonomous_cycle(args: argparse.Namespace) -> int:
    """Full autonomy: ingest → retrain → queues → propose → publish long + shorts."""
    import subprocess

    from agent_autonomy import is_full_autonomy

    cfg = load_agent_cfg(_REPO)
    if not is_full_autonomy(_REPO) and not args.force:
        _log("ERROR: autonomy_mode!=full in agent_permissions.json (pass --force to override)")
        return 3
    if not cfg.get("auto_publish") and not args.force:
        _log("ERROR: edit_learning_agent auto_publish=false")
        return 3

    cycle = cfg.get("autonomous_cycle") or {}
    py = _REPO / ".venv" / "bin" / "python3"
    exe = str(py) if py.is_file() else sys.executable
    results: dict[str, Any] = {"autonomy": "full", "steps": {}}

    # 1) inbox CSV
    if cycle.get("ingest_inbox", True):
        inbox = _REPO / "data" / "edit_agent" / "inbox"
        n = 0
        if inbox.is_dir():
            for csv in sorted(inbox.glob("*.csv")):
                r = ingest_csv(csv, repo=_REPO)
                n += 1
                processed = inbox / "processed"
                processed.mkdir(parents=True, exist_ok=True)
                csv.rename(processed / f"{csv.name}.{datetime.now().strftime('%Y%m%d_%H%M%S')}")
                _log(f"ingested {csv.name}: {r.get('label_counts')}")
        results["steps"]["ingest"] = {"n_csv": n}

    # 2) retrain + queues (skip if Video Training Agent already succeeded today)
    if cycle.get("retrain", True):
        skip_retrain = False
        try:
            from video_training_agent_v1 import training_ran_today

            skip_retrain = training_ran_today(repo=_REPO)
        except Exception as exc:
            _log(f"WARN: training_ran_today check failed: {exc}")
        if skip_retrain:
            _log("retrain skipped: video_training_agent already ran today")
            results["steps"]["retrain"] = {"rc": 0, "skipped": "video_training_agent_ran_today"}
        else:
            rc = cmd_retrain(argparse.Namespace())
            results["steps"]["retrain"] = {"rc": rc}
    if cycle.get("apply_queues", True):
        rc = cmd_apply_queues(argparse.Namespace())
        results["steps"]["apply_queues"] = {"rc": rc}
    if cycle.get("propose_day", True):
        rc = cmd_propose_day(argparse.Namespace(date="", duration=0.0))
        results["steps"]["propose_day"] = {"rc": rc}

    # 3) publish long (scheduled)
    if cycle.get("publish_long", True) and not args.skip_publish:
        long_script = _HERE / "nyc_long_daily_build_v1.py"
        cmd = [exe, str(long_script)]
        if args.dry_run:
            cmd.append("--dry-run")
        _log("autonomous publish LONG: " + " ".join(cmd[-2:]))
        r = subprocess.run(cmd, cwd=str(_REPO))
        results["steps"]["publish_long"] = {"rc": r.returncode}

    # 4) publish shorts
    if cycle.get("publish_shorts", True) and not args.skip_publish:
        shorts = _HERE / "nyc_hook_short.py"
        n = int(cycle.get("shorts_count") or 10)
        cmd = [
            exe, str(shorts),
            "--count", str(n),
            "--upload",
            "--privacy", str(cycle.get("shorts_privacy") or "unlisted"),
        ]
        if cycle.get("shorts_schedule", True):
            cmd.append("--schedule")
        if args.dry_run:
            cmd.append("--dry-run")
        _log("autonomous publish SHORTS: " + " ".join(cmd))
        r = subprocess.run(cmd, cwd=str(_REPO))
        results["steps"]["publish_shorts"] = {"rc": r.returncode}

    results["ok"] = all(
        (v.get("rc", 0) == 0)
        for k, v in results["steps"].items()
        if isinstance(v, dict) and "rc" in v
    )
    results["at"] = _utc()
    out = _REPO / "data" / "edit_agent" / "last_autonomous_cycle.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0 if results["ok"] else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_in = sub.add_parser("ingest-csv", help="Import Studio CSV → outcomes + labels")
    p_in.add_argument("--path", required=True)
    p_in.set_defaults(func=cmd_ingest_csv)

    p_rt = sub.add_parser("retrain", help="Retrain clip window + driving_value weights")
    p_rt.set_defaults(func=cmd_retrain)

    p_pr = sub.add_parser("propose-day", help="Write next-day pick/cut proposal JSON")
    p_pr.add_argument("--date", default="")
    p_pr.add_argument("--duration", type=float, default=0.0)
    p_pr.set_defaults(func=cmd_propose_day)

    p_aq = sub.add_parser("apply-queues", help="Refresh recommended_* queues (no upload)")
    p_aq.set_defaults(func=cmd_apply_queues)

    p_sp = sub.add_parser("score-path", help="Lookup queue score for a source path")
    p_sp.add_argument("--path", required=True)
    p_sp.set_defaults(func=cmd_score_path)

    p_auto = sub.add_parser(
        "autonomous-cycle",
        help="FULL autonomy: ingest→retrain→queues→publish long+shorts (no human gate)",
    )
    p_auto.add_argument("--dry-run", action="store_true")
    p_auto.add_argument("--skip-publish", action="store_true")
    p_auto.add_argument("--force", action="store_true", help="Ignore autonomy config guards")
    p_auto.set_defaults(func=cmd_autonomous_cycle)

    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
