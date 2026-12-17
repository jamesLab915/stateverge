"""YouTube experiment manifest + manual import + feedback adapter."""

from __future__ import annotations

import csv
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.music_label_agent.memory import append_youtube_snapshot, read_jsonl, _append_jsonl
from agents.music_label_agent.performance_norm import (
    channel_baseline,
    detect_winner,
    normalized_performance_score,
)


def new_experiment_id() -> str:
    return f"ytexp_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S')}_{uuid.uuid4().hex[:6]}"


def create_youtube_experiment(
    *,
    production_lineage_id: str,
    song_id: str,
    strategy_id: str,
    fmt: str,
    duration_sec: float,
    title: str,
    output_path: str,
    publish_time: str | None = None,
    youtube_video_id: str | None = None,
) -> dict[str, Any]:
    exp = {
        "experiment_id": new_experiment_id(),
        "production_lineage_id": production_lineage_id,
        "song_id": song_id,
        "strategy_id": strategy_id,
        "format": fmt,
        "duration_sec": duration_sec,
        "title": title,
        "output_path": output_path,
        "publish_time": publish_time,
        "youtube_video_id": youtube_video_id,
        "baseline_window": "pre_publish",
        "measurement_windows": ["24h", "72h", "7d"],
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "prepared",
    }
    _append_jsonl("youtube_experiments.jsonl", exp)
    return exp


def import_analytics_file(path: Path, *, simulated: bool = False) -> list[dict[str, Any]]:
    """Import CSV or JSON analytics; never drop rows for missing optional fields."""
    path = path.expanduser()
    rows: list[dict[str, Any]] = []
    if path.suffix.lower() == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        rows = raw if isinstance(raw, list) else [raw]
    elif path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
    else:
        raise ValueError(f"Unsupported format: {path.suffix}")

    baseline = channel_baseline()
    imported: list[dict[str, Any]] = []
    for row in rows:
        norm_row = _normalize_import_row(row, simulated=simulated)
        perf = normalized_performance_score(norm_row, baseline=baseline)
        snap = {
            **norm_row,
            **perf,
            "imported_at": datetime.now(timezone.utc).isoformat(),
            "import_source": str(path),
        }
        append_youtube_snapshot(snap)
        imported.append(snap)

        exp_id = norm_row.get("experiment_id")
        if exp_id:
            detection = detect_winner(perf, row=norm_row)
            snap["winner_detection"] = detection
            if detection.get("verdict") == "CONFIRMED_WINNER":
                _append_jsonl("confirmed_winners.jsonl", {**snap, "detection": detection})
            elif detection.get("verdict") == "POSSIBLE_WINNER":
                _append_jsonl("possible_winners.jsonl", {**snap, "detection": detection})

    return imported


def _normalize_import_row(row: dict[str, Any], *, simulated: bool) -> dict[str, Any]:
    def g(*keys: str, default=None):
        for k in keys:
            if k in row and row[k] not in (None, ""):
                return row[k]
        return default

    def num(v: Any) -> float | None:
        if v in (None, ""):
            return None
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    views = num(g("views", "view_count"))
    imp = num(g("impressions")) or views
    return {
        "youtube_video_id": g("youtube_video_id", "video_id"),
        "experiment_id": g("experiment_id"),
        "production_lineage_id": g("production_lineage_id"),
        "strategy_id": g("strategy_id"),
        "song_id": g("song_id"),
        "format": g("format", default="long"),
        "duration_sec": num(g("duration_sec", "duration")),
        "timestamp": g("timestamp", "measured_at", default=datetime.now(timezone.utc).isoformat()),
        "measurement_window": g("measurement_window", "window", default="72h"),
        "impressions": imp,
        "views": views,
        "watch_time": num(g("watch_time", "estimated_minutes_watched")),
        "average_view_duration": num(g("average_view_duration", "avg_view_duration")),
        "average_percentage_viewed": num(g("average_percentage_viewed", "avg_pct_viewed")),
        "likes": num(g("likes", "like_count")),
        "comments": num(g("comments", "comment_count")),
        "subscribers_gained": num(g("subscribers_gained", "subs_gained")),
        "ctr": num(g("ctr")),
        "traffic_sources": g("traffic_sources"),
        "publish_age_hours": num(g("publish_age_hours", "age_hours")),
        "simulated": simulated or str(g("simulated", default="")).lower() in ("true", "1", "yes"),
    }


def fetch_youtube_feedback(*, video_ids: list[str] | None = None) -> dict[str, Any]:
    """Adapter wrapping existing youtube_analytics if available."""
    repo = Path(__file__).resolve().parents[2]
    src = repo / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))
    try:
        from stateverge.autonomous.youtube_analytics import fetch_video_stats, DATA_SOURCE
        from stateverge.autonomous.youtube_auth import build_youtube_service

        token = Path(__file__).resolve().parents[2] / "data" / "youtube" / "token_music.json"
        if not token.is_file():
            return {"status": "fallback_manual", "reason": "token_missing", "data_source": "MANUAL_IMPORT"}
        yt = build_youtube_service(token)
        exps = read_jsonl("youtube_experiments.jsonl", limit=50)
        ids = video_ids or [e.get("youtube_video_id") for e in exps if e.get("youtube_video_id")]
        ids = [i for i in ids if i]
        if not ids:
            return {"status": "no_video_ids", "data_source": DATA_SOURCE}
        stats = fetch_video_stats(yt, ids)
        imported = import_analytics_file_from_rows(stats, simulated=False)
        return {"status": "ok", "imported": len(imported), "data_source": DATA_SOURCE}
    except Exception as exc:  # noqa: BLE001
        return {"status": "fallback_manual", "reason": str(exc), "data_source": "MANUAL_IMPORT"}


def import_analytics_file_from_rows(rows: list[dict[str, Any]], *, simulated: bool = False) -> list[dict[str, Any]]:
    baseline = channel_baseline()
    imported = []
    for row in rows:
        norm = _normalize_import_row(row, simulated=simulated)
        perf = normalized_performance_score(norm, baseline=baseline)
        snap = {**norm, **perf, "imported_at": datetime.now(timezone.utc).isoformat()}
        append_youtube_snapshot(snap)
        imported.append(snap)
    return imported
