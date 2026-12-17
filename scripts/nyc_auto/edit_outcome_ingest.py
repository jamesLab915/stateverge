#!/usr/bin/env python3
"""Ingest YouTube Studio CSV metrics → edit outcomes + driving_value labels.

CSV columns (flexible): video_id, title, ctr, retention, views_7d, impressions
(ctr/retention may be fractions 0-1 or percents 0-100).
"""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from edit_decision_ledger import index_by_video_id, load_agent_cfg, iter_decisions


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _f(val: Any) -> float | None:
    if val is None or val == "":
        return None
    try:
        s = str(val).strip().replace("%", "").replace(",", "")
        return float(s)
    except ValueError:
        return None


def _normalize_rate(v: float | None) -> float | None:
    if v is None:
        return None
    # Studio sometimes exports 4.2 meaning 4.2%
    if v > 1.5:
        return v / 100.0
    return v


def load_studio_csv(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        for raw in reader:
            # normalize keys
            norm = {str(k or "").strip().lower().replace(" ", "_"): v for k, v in raw.items()}
            vid = (
                norm.get("video_id")
                or norm.get("content")
                or norm.get("video")
                or ""
            )
            vid = str(vid).strip()
            if "youtube.com" in vid:
                from edit_decision_ledger import parse_video_id_from_text

                vid = parse_video_id_from_text(vid) or vid
            if not vid:
                continue
            ctr = _normalize_rate(_f(norm.get("ctr") or norm.get("click_through_rate") or norm.get("impressions_click_through_rate")))
            ret = _normalize_rate(
                _f(
                    norm.get("retention")
                    or norm.get("average_view_percentage")
                    or norm.get("average_percentage_viewed")
                    or norm.get("avg_view_percentage")
                )
            )
            views = _f(norm.get("views_7d") or norm.get("views") or norm.get("views_48h"))
            rows.append(
                {
                    "video_id": vid,
                    "title": norm.get("title") or norm.get("video_title") or "",
                    "ctr": ctr,
                    "retention": ret,
                    "views_7d": int(views) if views is not None else None,
                    "impressions": _f(norm.get("impressions")),
                }
            )
    return rows


def label_row(row: dict[str, Any], thresholds: dict[str, Any]) -> str:
    good = thresholds.get("good") or {}
    bad = thresholds.get("bad") or {}
    ctr = row.get("ctr")
    ret = row.get("retention")
    views = row.get("views_7d")

    bad_hits = 0
    if ctr is not None and ctr <= float(bad.get("ctr_max") or 0.015):
        bad_hits += 1
    if ret is not None and ret <= float(bad.get("retention_max") or 0.18):
        bad_hits += 1
    if views is not None and views <= int(bad.get("views_7d_max") or 25):
        bad_hits += 1
    if bad_hits >= 2:
        return "bad"

    good_hits = 0
    if ctr is not None and ctr >= float(good.get("ctr_min") or 0.04):
        good_hits += 1
    if ret is not None and ret >= float(good.get("retention_min") or 0.35):
        good_hits += 1
    if views is not None and views >= int(good.get("views_7d_min") or 80):
        good_hits += 1
    if good_hits >= 2:
        return "good"
    return "meh"


def write_outcomes(
    rows: list[dict[str, Any]],
    *,
    repo: Path,
    cfg: dict[str, Any],
) -> Path:
    rel = ((cfg.get("paths") or {}).get("outcomes") or "data/edit_agent/outcomes.jsonl")
    path = Path(rel) if Path(rel).is_absolute() else repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    # merge by video_id (latest wins)
    existing: dict[str, dict[str, Any]] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                o = json.loads(line)
            except json.JSONDecodeError:
                continue
            vid = str(o.get("video_id") or "")
            if vid:
                existing[vid] = o
    for row in rows:
        existing[str(row["video_id"])] = row
    with path.open("w", encoding="utf-8") as fh:
        for o in existing.values():
            fh.write(json.dumps(o, ensure_ascii=False) + "\n")
    return path


def sync_driving_value_labels(
    outcomes: list[dict[str, Any]],
    *,
    repo: Path,
    cfg: dict[str, Any],
) -> Path:
    """Map outcomes → driving_value labels keep/reject via ledger source_id."""
    rel = ((cfg.get("paths") or {}).get("labels_path") or "data/driving_value/labels.json")
    path = Path(rel) if Path(rel).is_absolute() else repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"version": 1, "labels": {}}
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    labels = data.get("labels") if isinstance(data.get("labels"), dict) else {}
    by_vid = index_by_video_id(repo)
    updated = 0
    for oc in outcomes:
        vid = str(oc.get("video_id") or "")
        dec = by_vid.get(vid)
        if not dec:
            continue
        sid = str(dec.get("source_id") or "")
        src_path = str(dec.get("source_path") or "")
        key = sid or src_path
        if not key:
            continue
        lab = labels.get(key) if isinstance(labels.get(key), dict) else {}
        label = str(oc.get("label") or "meh")
        lab = {
            **lab,
            "path": src_path or lab.get("path"),
            "outcome_label": label,
            "video_id": vid,
            "updated_at": _utc(),
            "keep": True if label == "good" else (False if label == "bad" else lab.get("keep")),
            "reject": True if label == "bad" else False,
            "ctr": oc.get("ctr"),
            "retention": oc.get("retention"),
            "views_7d": oc.get("views_7d"),
        }
        labels[key] = lab
        # also index by driving_value style id if present on decision
        if dec.get("id"):
            labels[str(dec["id"])] = lab
        updated += 1
    data["labels"] = labels
    data["updated_at"] = _utc()
    data["outcome_sync"] = {"n": updated, "at": _utc()}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def ingest_csv(csv_path: Path, *, repo: Path) -> dict[str, Any]:
    cfg = load_agent_cfg(repo)
    thresholds = cfg.get("outcome_thresholds") or {}
    raw = load_studio_csv(csv_path)
    by_vid = index_by_video_id(repo)
    outcomes: list[dict[str, Any]] = []
    for row in raw:
        label = label_row(row, thresholds)
        dec = by_vid.get(str(row["video_id"]))
        outcomes.append(
            {
                **row,
                "label": label,
                "ingested_at": _utc(),
                "matched_decision_id": (dec or {}).get("decision_id"),
                "source_path": (dec or {}).get("source_path"),
                "sku": (dec or {}).get("sku"),
            }
        )
    out_path = write_outcomes(outcomes, repo=repo, cfg=cfg)
    labels_path = sync_driving_value_labels(outcomes, repo=repo, cfg=cfg)
    return {
        "ok": True,
        "n_csv": len(raw),
        "n_outcomes": len(outcomes),
        "n_matched_ledger": sum(1 for o in outcomes if o.get("matched_decision_id")),
        "outcomes_path": str(out_path),
        "labels_path": str(labels_path),
        "label_counts": {
            "good": sum(1 for o in outcomes if o["label"] == "good"),
            "meh": sum(1 for o in outcomes if o["label"] == "meh"),
            "bad": sum(1 for o in outcomes if o["label"] == "bad"),
        },
    }


def load_outcomes(repo: Path) -> list[dict[str, Any]]:
    cfg = load_agent_cfg(repo)
    rel = ((cfg.get("paths") or {}).get("outcomes") or "data/edit_agent/outcomes.jsonl")
    path = Path(rel) if Path(rel).is_absolute() else repo / rel
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows
