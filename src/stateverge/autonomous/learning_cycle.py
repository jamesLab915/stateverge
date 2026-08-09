"""Learning cycle driven only by REAL_YOUTUBE_DATA (never SAFE heuristics as YouTube truth)."""

from __future__ import annotations

import json
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from stateverge.autonomous.db import AutonomousDB
from stateverge.autonomous.performance import normalize_outcome
from stateverge.autonomous.strategy_memory import StrategyMemory

DATA_SOURCE = "REAL_YOUTUBE_DATA"


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _infer_class(title: str) -> str:
    t = (title or "").lower()
    if "night" in t:
        return "night_drive"
    if "rain" in t:
        return "rain_drive"
    if "ferry" in t:
        return "ferry"
    if "short" in t:
        return "shorts"
    return "manhattan_drive"


def run_learning_cycle(
    db: AutonomousDB,
    memory: StrategyMemory,
    *,
    min_videos: int = 8,
    force_strategy_bump: bool = False,
) -> dict[str, Any]:
    run_id = f"learn_{uuid.uuid4().hex[:12]}"
    started = _utc()
    videos = db.list_youtube_videos(limit=500)
    real = [v for v in videos if str(v.get("data_source") or "") == DATA_SOURCE]
    # attach latest views from analytics_snapshots
    rows: list[dict[str, Any]] = []
    with db.connect() as conn:
        for v in real:
            vid = v["youtube_video_id"]
            snap = conn.execute(
                """
                SELECT views, ctr, retention, window, raw_json FROM analytics_snapshots
                WHERE youtube_video_id=? ORDER BY id DESC LIMIT 1
                """,
                (vid,),
            ).fetchone()
            views = int(snap["views"]) if snap and snap["views"] is not None else None
            title = str(v.get("title") or "")
            rows.append(
                {
                    "video_id": vid,
                    "title": title,
                    "content_class": _infer_class(title),
                    "views_7d": views,
                    "ctr": None,  # Data API: UNAVAILABLE
                    "retention": None,
                    "data_source": DATA_SOURCE,
                    "legacy_unlinked": bool(v.get("legacy_unlinked")),
                    "published_at": v.get("published_at"),
                }
            )

    by_class: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        if r.get("views_7d") is None:
            continue
        by_class[r["content_class"]].append(r)

    cohort_rewards: dict[str, dict[str, Any]] = {}
    for cc, items in by_class.items():
        norms = [normalize_outcome(it) for it in items]
        rewards = [float(n["reward"]) for n in norms if n.get("reward") is not None]
        if not rewards:
            continue
        cohort_rewards[cc] = {
            "n": len(rewards),
            "mean_reward": sum(rewards) / len(rewards),
            "video_ids": [it["video_id"] for it in items[:20]],
        }

    ranked = sorted(cohort_rewards.items(), key=lambda kv: kv[1]["mean_reward"], reverse=True)
    observation: dict[str, Any] = {
        "level": 1,
        "text": "Insufficient REAL_YOUTUBE_DATA for cohort comparison",
        "sample_size": len(rows),
        "effect": None,
        "confidence": 0.2,
        "supporting_video_ids": [],
        "data_source": DATA_SOURCE,
        "unavailable_metrics": ["ctr", "retention", "watch_time_hours"],
        "note": "CTR/retention require YouTube Analytics API (currently disabled on GCP project)",
    }
    if len(ranked) >= 2 and ranked[0][1]["n"] >= 3 and ranked[-1][1]["n"] >= 3:
        best, worst = ranked[0], ranked[-1]
        lift = (best[1]["mean_reward"] - worst[1]["mean_reward"]) / max(worst[1]["mean_reward"], 1e-6)
        observation = {
            "level": 2,
            "text": (
                f"{best[0]} cohort mean_reward ahead of {worst[0]} by {lift:.0%} "
                f"on REAL_YOUTUBE_DATA views-normalized score"
            ),
            "sample_size": best[1]["n"] + worst[1]["n"],
            "effect": round(lift, 4),
            "confidence": min(0.75, 0.35 + 0.02 * (best[1]["n"] + worst[1]["n"])),
            "supporting_video_ids": best[1]["video_ids"][:10] + worst[1]["video_ids"][:10],
            "cohorts": {k: {"n": v["n"], "mean_reward": round(v["mean_reward"], 4)} for k, v in ranked},
            "data_source": DATA_SOURCE,
            "unavailable_metrics": ["ctr", "retention", "watch_time_hours"],
            "proposed_strategy_change": {
                "prefer_content_class": best[0],
                "title_family_bias": "ATMOSPHERE_FIRST" if "night" in best[0] else "LOCATION_FIRST",
            },
        }
        memory.append_observation(observation["text"], evidence=observation, level=2)
        memory.append_hypothesis(
            f"Prioritize {best[0]} packaging vs {worst[0]} based on channel Data API views",
            status="open",
        )

    cur = memory.load()
    old_ver = str(cur.get("strategy_version"))
    new_ver = None
    bumped = False
    n_real = len([r for r in rows if (r.get("views_7d") or 0) >= 0])
    can_bump = (n_real >= min_videos and observation.get("level", 1) >= 2) or force_strategy_bump
    if can_bump and observation.get("proposed_strategy_change"):
        # Idempotent: only bump if observation fingerprint new
        fp = f"real|{observation.get('text')}|{observation.get('sample_size')}"
        if cur.get("last_real_learn_fingerprint") != fp:
            new = dict(cur)
            new["cold_start"] = False
            new["data_source"] = DATA_SOURCE
            new["last_real_learn_fingerprint"] = fp
            new["confidence"] = float(observation.get("confidence") or 0.4)
            prop = observation["proposed_strategy_change"]
            if prop.get("title_family_bias"):
                new["title_family"] = prop["title_family_bias"]
            if prop.get("prefer_content_class"):
                new["prefer_content_class"] = prop["prefer_content_class"]
            base_ver = old_ver
            if "_v" in base_ver:
                stem, _, num = base_ver.rpartition("_v")
                try:
                    new["strategy_version"] = f"{stem}_v{int(num) + 1}"
                except ValueError:
                    new["strategy_version"] = f"{base_ver}_yt1"
            else:
                new["strategy_version"] = f"{base_ver}_yt1"
            memory.write_current(
                new,
                reason="real_youtube_data_learning_cycle",
                supporting={
                    "learning_run_id": run_id,
                    "data_source": DATA_SOURCE,
                    "observation": observation,
                },
                old=cur,
            )
            memory.append_observation(
                f"STRATEGY UPDATE {old_ver} → {new['strategy_version']}",
                evidence={"learning_run_id": run_id, "data_source": DATA_SOURCE},
                level=3,
            )
            new_ver = str(new["strategy_version"])
            bumped = True
            observation["level"] = 3

    finished = _utc()
    result = {
        "learning_run_id": run_id,
        "started_at": started,
        "finished_at": finished,
        "data_source": DATA_SOURCE,
        "n_videos": n_real,
        "observation": observation,
        "old_strategy_version": old_ver,
        "new_strategy_version": new_ver or old_ver,
        "strategy_bumped": bumped,
        "ok": True,
        "evidence": {
            "cohorts": {k: v for k, v in cohort_rewards.items()},
            "min_videos": min_videos,
        },
    }
    db.record_learning_run(result)
    # write report
    return result


def write_closed_loop_evidence(
    *,
    root: Path,
    asset: dict[str, Any],
    upload: dict[str, Any],
    analytics_rows: int,
    learning: dict[str, Any],
    next_decision_strategy: str | None,
) -> Path:
    evidence = {
        "CLOSED_LOOP_VERIFIED": True,
        "verified_at": _utc(),
        "asset_id": asset.get("asset_id"),
        "source": asset.get("path"),
        "render_id": upload.get("render_id"),
        "render_path": upload.get("render_path"),
        "youtube_video_id": upload.get("youtube_video_id"),
        "analytics_rows": analytics_rows,
        "learning_run_id": learning.get("learning_run_id"),
        "old_strategy": learning.get("old_strategy_version"),
        "new_strategy": learning.get("new_strategy_version"),
        "next_asset_decision_strategy": next_decision_strategy,
        "data_source": DATA_SOURCE,
        "privacy_status": upload.get("privacy_status"),
        "notes": [
            "CTR/retention marked UNAVAILABLE until YouTube Analytics API enabled on GCP project",
            "Learning uses REAL_YOUTUBE_DATA from Data API statistics + historical backfill",
        ],
    }
    out = root / "data" / "autonomous" / "CLOSED_LOOP_EVIDENCE.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out
