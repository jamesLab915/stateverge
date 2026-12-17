#!/usr/bin/env python3
"""Weekly EN channel quality review — flag low CTR / retention / views for hide/redo."""
from __future__ import annotations

import argparse
import csv
import json
from datetime import date, datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCHEDULE = REPO / "config" / "stateverge_music_en_publish_schedule.json"
LEDGER = Path("/Volumes/SV_CACHE/stateverge_music_channel_auto/ledger/mv_publish_ledger.json")
DEFAULT_OUT = REPO / "data" / "youtube_music_en_analytics" / "weekly_reviews"


def _week_id(d: date | None = None) -> str:
    d = d or date.today()
    iso = d.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _load_thresholds() -> dict:
    if SCHEDULE.is_file():
        qr = json.loads(SCHEDULE.read_text()).get("quality_review") or {}
        return {
            "ctr_below": float(qr.get("auto_hide_ctr_below") or 0.02),
            "retention_below": float(qr.get("auto_hide_retention_below") or 0.30),
            "views_7d_below": int(qr.get("auto_hide_views_after_7d_below") or 50),
        }
    return {"ctr_below": 0.02, "retention_below": 0.30, "views_7d_below": 50}


def _load_manual_csv(path: Path) -> list[dict]:
    """CSV columns: video_id,title,ctr,retention,views_7d,impressions (from Studio export)."""
    if not path.is_file():
        return []
    rows = []
    with path.open(newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            rows.append(row)
    return rows


def _load_ledger_uploads() -> list[dict]:
    if not LEDGER.is_file():
        return []
    data = json.loads(LEDGER.read_text(encoding="utf-8"))
    out = []
    for row in (data.get("entries") or {}).values():
        if str(row.get("state")) != "uploaded":
            continue
        vid = str(row.get("youtube_video_id") or "").strip()
        if not vid:
            continue
        out.append(
            {
                "video_id": vid,
                "title": row.get("youtube_title") or row.get("song_title") or "",
                "song_title": row.get("song_title") or "",
                "ctr": None,
                "retention": None,
                "views_7d": None,
            }
        )
    return out


def review_rows(rows: list[dict], thresholds: dict) -> dict:
    thumb_redo: list[dict] = []
    content_hide: list[dict] = []
    algorithm_skip: list[dict] = []
    ok: list[dict] = []

    for row in rows:
        ctr = row.get("ctr")
        ret = row.get("retention")
        views = row.get("views_7d")
        issues = []

        try:
            ctr_f = float(ctr) if ctr not in (None, "") else None
        except ValueError:
            ctr_f = None
        try:
            ret_f = float(ret) if ret not in (None, "") else None
        except ValueError:
            ret_f = None
        try:
            views_i = int(float(views)) if views not in (None, "") else None
        except ValueError:
            views_i = None

        if ctr_f is not None and ctr_f < thresholds["ctr_below"]:
            issues.append("thumbnail_redo")
            thumb_redo.append({**row, "ctr": ctr_f, "issues": issues})
        if ret_f is not None and ret_f < thresholds["retention_below"]:
            issues.append("content_hide")
            content_hide.append({**row, "retention": ret_f, "issues": issues})
        if views_i is not None and views_i < thresholds["views_7d_below"]:
            issues.append("algorithm_skip")
            algorithm_skip.append({**row, "views_7d": views_i, "issues": issues})
        if not issues:
            ok.append(row)

    return {
        "week": _week_id(),
        "reviewed_at": datetime.now(timezone.utc).isoformat(),
        "thresholds": thresholds,
        "total_reviewed": len(rows),
        "performance": {
            "ok": ok,
            "thumbnail_redo": thumb_redo,
            "content_hide": content_hide,
            "algorithm_skip": algorithm_skip,
        },
        "issues_summary": {
            "thumbnail_redo": len(thumb_redo),
            "content_hide": len(content_hide),
            "algorithm_skip": len(algorithm_skip),
        },
        "actions": {
            "hide_video_ids": [r["video_id"] for r in content_hide + algorithm_skip if r.get("video_id")],
            "thumbnail_redo_video_ids": [r["video_id"] for r in thumb_redo if r.get("video_id")],
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Weekly EN music channel quality review")
    ap.add_argument("--csv", type=Path, help="YouTube Studio export CSV with ctr/retention/views")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    thresholds = _load_thresholds()
    rows = _load_manual_csv(args.csv) if args.csv else _load_ledger_uploads()
    if not rows:
        print("No rows to review. Pass --csv with Studio export or ensure ledger has uploads.")
        return 1

    report = review_rows(rows, thresholds)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_path = args.out_dir / f"weekly_review_{report['week']}.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Weekly review → {out_path}")
    print(f"  OK: {len(report['performance']['ok'])}")
    print(f"  Thumbnail redo: {report['issues_summary']['thumbnail_redo']}")
    print(f"  Content hide: {report['issues_summary']['content_hide']}")
    print(f"  Algorithm skip: {report['issues_summary']['algorithm_skip']}")
    if report["actions"]["hide_video_ids"]:
        print("  Suggest hide:", ", ".join(report["actions"]["hide_video_ids"][:10]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
