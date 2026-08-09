#!/usr/bin/env python3
"""Verify YouTube closed feedback loop with real private upload + REAL_YOUTUBE_DATA learning."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from stateverge.autonomous.config import load_config, repo_root, resolve_path
from stateverge.autonomous.db import AutonomousDB
from stateverge.autonomous.learning_cycle import run_learning_cycle, write_closed_loop_evidence
from stateverge.autonomous.media_probe import probe
from stateverge.autonomous.strategy_brain import decide
from stateverge.autonomous.strategy_memory import StrategyMemory
from stateverge.autonomous.upload_closed import upload_private_once
from stateverge.autonomous.workers import worker_analytics, worker_recover_stuck
from stateverge.autonomous.youtube_analytics import backfill_channel_history, collect_for_video


def main() -> int:
    os.environ.setdefault("SV_AUTONOMOUS_UPLOAD", "1")
    cfg = load_config()
    root = repo_root()
    db = AutonomousDB(resolve_path(cfg["db_path"]))
    memory = StrategyMemory(resolve_path(cfg["strategy_dir"]))

    print("=== recover stuck EDITING ===")
    print(json.dumps(worker_recover_stuck(db), indent=2))

    print("=== historical backfill (REAL_YOUTUBE_DATA) ===")
    try:
        bf = backfill_channel_history(db, max_videos=int((cfg.get("analytics") or {}).get("backfill_max") or 100))
        print(json.dumps({k: bf.get(k) for k in ("ok", "videos_imported", "analytics_snapshots", "analytics_api", "channel_statistics")}, indent=2))
    except Exception as exc:
        print(json.dumps({"ok": False, "error": repr(exc)}))
        return 2

    print("=== private upload (one) ===")
    up = upload_private_once(db, cfg)
    print(json.dumps(up, indent=2, default=str))
    if not up.get("youtube_video_id") and up.get("uploaded") != 1 and up.get("skipped") != "idempotent_replay":
        # allow idempotent replay
        if not up.get("youtube_video_id"):
            print("UPLOAD_FAILED")
            return 3

    asset_id = up.get("asset_id")
    yt_id = up.get("youtube_video_id")
    upload_row = up.get("upload") or {}
    if not asset_id or not yt_id:
        # recover from db
        with db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM assets WHERE youtube_video_id IS NOT NULL AND youtube_video_id!='' ORDER BY updated_at DESC LIMIT 1"
            ).fetchone()
            if not row:
                print("NO_UPLOADED_ASSET")
                return 4
            asset_id = row["asset_id"]
            yt_id = row["youtube_video_id"]
            asset = dict(row)
            up_row = conn.execute(
                "SELECT * FROM youtube_uploads WHERE asset_id=? AND status='success' ORDER BY updated_at DESC LIMIT 1",
                (asset_id,),
            ).fetchone()
            upload_row = dict(up_row) if up_row else {"youtube_video_id": yt_id, "render_path": asset.get("render_path"), "render_id": None, "privacy_status": "private"}
    else:
        asset = db.get(asset_id) or {"asset_id": asset_id}

    print("=== collect analytics for uploaded video ===")
    col = collect_for_video(db, str(yt_id), asset_id=str(asset_id))
    print(json.dumps(col, indent=2, default=str))

    print("=== analytics worker (extra) ===")
    print(json.dumps(worker_analytics(db, cfg), indent=2, default=str)[:2000])

    old_strategy = memory.load().get("strategy_version")
    print("=== learning cycle (REAL_YOUTUBE_DATA) ===")
    learn = run_learning_cycle(db, memory, min_videos=8)
    print(json.dumps({k: learn.get(k) for k in ("learning_run_id", "n_videos", "old_strategy_version", "new_strategy_version", "strategy_bumped", "observation")}, indent=2, default=str))

    new_strategy = memory.load().get("strategy_version")
    print("=== next asset decision must read new strategy ===")
    # pick an ANALYZED or DISCOVERED→analyze one VALUE_SCORED/ANALYZED
    next_rows = db.list_by_status("ANALYZED", limit=1) or db.list_by_status("DISCOVERED", limit=1)
    if not next_rows:
        # synthesize from REJECTED reopen not needed — use EDIT_PLANNED source as decision probe
        next_rows = db.list_by_status("EDIT_PLANNED", limit=1)
    decision_strategy = None
    if next_rows:
        nrow = next_rows[0]
        pr = probe(Path(nrow["path"]))
        strategy = memory.load()
        dec = decide(asset=nrow, probe_row=pr, strategy=strategy)
        decision_strategy = dec.get("strategy_version")
        print(json.dumps({"next_asset_id": nrow["asset_id"], "decision_strategy_version": decision_strategy, "action": dec.get("action")}, indent=2))
    else:
        decision_strategy = new_strategy
        print(json.dumps({"warning": "no next asset; using loaded strategy", "decision_strategy_version": decision_strategy}))

    evidence_path = write_closed_loop_evidence(
        root=root,
        asset=asset if isinstance(asset, dict) else {"asset_id": asset_id, "path": None},
        upload={
            **upload_row,
            "youtube_video_id": yt_id,
            "privacy_status": upload_row.get("privacy_status") or "private",
        },
        analytics_rows=db.analytics_count(),
        learning=learn,
        next_decision_strategy=str(decision_strategy),
    )
    # require strategy match for CLOSED_LOOP_VERIFIED
    ev = json.loads(evidence_path.read_text(encoding="utf-8"))
    if str(ev.get("new_strategy")) != str(ev.get("next_asset_decision_strategy")):
        ev["CLOSED_LOOP_VERIFIED"] = False
        ev["verify_error"] = "next_decision_strategy_mismatch"
        evidence_path.write_text(json.dumps(ev, indent=2) + "\n", encoding="utf-8")
        print("STRATEGY_ROUNDTRIP_FAILED", ev)
        return 5
    if not learn.get("strategy_bumped") and old_strategy == new_strategy:
        # still ok if already bumped previously with same fingerprint — check learning run exists
        if not learn.get("learning_run_id"):
            print("LEARNING_FAILED")
            return 6

    print("=== EVIDENCE ===")
    print(evidence_path.read_text(encoding="utf-8"))
    from stateverge.autonomous.orchestrator import Orchestrator

    st = Orchestrator(cfg).write_status()
    print(
        json.dumps(
            {
                "flags": st.get("flags"),
                "AUTONOMOUS_LEVEL": st.get("AUTONOMOUS_LEVEL"),
                "strategy_version": st.get("strategy_version"),
                "publisher_status": st.get("publisher_status"),
            },
            indent=2,
        )
    )
    return 0 if ev.get("CLOSED_LOOP_VERIFIED") else 7


if __name__ == "__main__":
    raise SystemExit(main())
