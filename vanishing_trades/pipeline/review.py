"""人工审核队列 —— private 上传成功后进入队列，审核通过后再公开。"""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import settings
from pipeline.log import get_logger

log = get_logger("review")

COLUMNS = (
    "review_id",
    "trade",
    "lang",
    "title",
    "video_path",
    "thumbnail_path",
    "metadata_path",
    "quality_report_path",
    "youtube_video_id",
    "youtube_url",
    "upload_privacy",
    "status",
    "created_at",
    "uploaded_at",
    "approved_at",
    "published_at",
    "notes",
)

VALID_STATUSES = frozenset({
    "uploaded_private",
    "pending_review",
    "approved",
    "published",
    "rejected",
    "failed",
})

VALID_PRIVACY = frozenset({"private", "unlisted", "public"})


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _youtube_url(video_id: str) -> str:
    return f"https://youtu.be/{video_id}" if video_id else ""


def _queue_path() -> Path:
    return settings.root / "data" / "review" / "review_queue.csv"


def _ensure_queue_file() -> Path:
    path = _queue_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(COLUMNS))
            writer.writeheader()
    return path


def _read_rows() -> list[dict[str, str]]:
    path = _ensure_queue_file()
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            return []
        rows: list[dict[str, str]] = []
        for raw in reader:
            row = {k.strip(): (v or "").strip() for k, v in raw.items()}
            if not row.get("review_id"):
                continue
            for col in COLUMNS:
                row.setdefault(col, "")
            # 兼容旧列名 video_id
            if not row.get("youtube_video_id") and row.get("video_id"):
                row["youtube_video_id"] = row["video_id"]
            rows.append(row)
        return rows


def _write_rows(rows: list[dict[str, str]]) -> None:
    path = _ensure_queue_file()
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(COLUMNS), extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({c: row.get(c, "") for c in COLUMNS})


def _find_row(rows: list[dict[str, str]], review_id: str) -> dict[str, str] | None:
    for row in rows:
        if row.get("review_id") == review_id:
            return row
    return None


def make_review_id(trade: str, lang: str) -> str:
    """trade_lang_YYYYMMDD_HHMMSS（UTC）。"""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    return f"{trade}_{lang}_{ts}"


def add_to_review_queue(
    trade: str,
    lang: str,
    title: str,
    video_path: str | Path,
    metadata_path: str | Path,
    youtube_video_id: str,
    upload_privacy: str,
    *,
    thumbnail_path: str | Path | None = None,
    quality_report_path: str | Path | None = None,
    status: str = "pending_review",
) -> str:
    """private 上传成功后写入审核队列。"""
    privacy = upload_privacy.strip().lower()
    if privacy not in VALID_PRIVACY:
        raise ValueError(f"无效 upload_privacy：{upload_privacy}")
    st = status.strip().lower()
    if st not in VALID_STATUSES:
        raise ValueError(f"无效 status：{status}")

    review_id = make_review_id(trade, lang)
    now = _now()
    row = {
        "review_id": review_id,
        "trade": trade,
        "lang": lang,
        "title": title,
        "video_path": str(video_path),
        "thumbnail_path": str(thumbnail_path or ""),
        "metadata_path": str(metadata_path),
        "quality_report_path": str(quality_report_path or ""),
        "youtube_video_id": youtube_video_id,
        "youtube_url": _youtube_url(youtube_video_id),
        "upload_privacy": privacy,
        "status": st,
        "created_at": now,
        "uploaded_at": now if youtube_video_id else "",
        "approved_at": "",
        "published_at": "",
        "notes": "",
    }
    rows = _read_rows()
    rows.append(row)
    _write_rows(rows)
    log.info(
        "已加入审核队列：%s（%s / %s, video=%s, status=%s）",
        review_id, trade, lang, youtube_video_id, st,
    )
    return review_id


def add_failed_review_item(
    trade: str,
    lang: str,
    title: str,
    video_path: str | Path,
    metadata_path: str | Path,
    upload_privacy: str,
    error: str,
    *,
    thumbnail_path: str | Path | None = None,
    quality_report_path: str | Path | None = None,
) -> str:
    """上传失败时写入 failed 记录。"""
    review_id = make_review_id(trade, lang)
    row = {
        "review_id": review_id,
        "trade": trade,
        "lang": lang,
        "title": title,
        "video_path": str(video_path),
        "thumbnail_path": str(thumbnail_path or ""),
        "metadata_path": str(metadata_path),
        "quality_report_path": str(quality_report_path or ""),
        "youtube_video_id": "",
        "youtube_url": "",
        "upload_privacy": upload_privacy.strip().lower(),
        "status": "failed",
        "created_at": _now(),
        "uploaded_at": "",
        "approved_at": "",
        "published_at": "",
        "notes": error.strip(),
    }
    rows = _read_rows()
    rows.append(row)
    _write_rows(rows)
    log.error("审核队列记录上传失败：%s — %s", review_id, error)
    return review_id


def list_review_queue(status: str | None = None) -> list[dict[str, str]]:
    rows = _read_rows()
    if status is None:
        return rows
    status = status.strip().lower()
    return [r for r in rows if r.get("status", "").lower() == status]


def approve_review_item(review_id: str) -> dict[str, str]:
    rows = _read_rows()
    row = _find_row(rows, review_id)
    if row is None:
        raise ValueError(f"找不到 review_id：{review_id}")
    cur = row.get("status", "")
    if cur == "published":
        raise ValueError(f"review_id {review_id} 已公开，无法改为 approved")
    if cur == "rejected":
        raise ValueError(f"review_id {review_id} 已拒绝，无法改为 approved")
    if cur == "failed":
        raise ValueError(f"review_id {review_id} 上传失败，无法批准")
    if cur not in ("pending_review", "uploaded_private", "approved"):
        raise ValueError(f"review_id {review_id} 状态 {cur} 不可批准")
    row["status"] = "approved"
    row["approved_at"] = _now()
    _write_rows(rows)
    log.info("已批准审核：%s", review_id)
    return row


def reject_review_item(review_id: str, notes: str = "") -> dict[str, str]:
    rows = _read_rows()
    row = _find_row(rows, review_id)
    if row is None:
        raise ValueError(f"找不到 review_id：{review_id}")
    row["status"] = "rejected"
    row["notes"] = notes.strip()
    _write_rows(rows)
    log.info("已拒绝审核：%s", review_id)
    return row


def mark_published(review_id: str) -> dict[str, str]:
    rows = _read_rows()
    row = _find_row(rows, review_id)
    if row is None:
        raise ValueError(f"找不到 review_id：{review_id}")
    row["status"] = "published"
    row["published_at"] = _now()
    row["upload_privacy"] = "public"
    _write_rows(rows)
    log.info("已公开：%s", review_id)
    return row


def mark_publish_failed(review_id: str, notes: str) -> dict[str, str]:
    rows = _read_rows()
    row = _find_row(rows, review_id)
    if row is None:
        raise ValueError(f"找不到 review_id：{review_id}")
    row["status"] = "failed"
    row["notes"] = notes.strip()
    _write_rows(rows)
    log.error("公开失败：%s — %s", review_id, notes)
    return row


def find_approved_pending_publish(limit: int | None = None) -> list[dict[str, str]]:
    """status=approved 且尚未 published 的条目（必须人工 approve 后才可公开）。"""
    pending = [
        r
        for r in _read_rows()
        if r.get("status") == "approved" and not r.get("published_at")
    ]
    if limit is not None and limit > 0:
        return pending[:limit]
    return pending


def format_review_table(rows: list[dict[str, str]]) -> str:
    if not rows:
        return "（审核队列为空。）"
    header = (
        f"{'REVIEW_ID':<36} {'TRADE':<16} {'LANG':<4} {'STATUS':<14} "
        f"{'VIDEO_ID':<14} TITLE"
    )
    lines = [header, "-" * len(header)]
    for r in rows:
        title = (r.get("title") or "")[:30]
        vid = r.get("youtube_video_id") or ""
        lines.append(
            f"{r.get('review_id', ''):<36} {r.get('trade', ''):<16} "
            f"{r.get('lang', ''):<4} {r.get('status', ''):<14} "
            f"{vid:<14} {title}"
        )
        url = r.get("youtube_url") or _youtube_url(vid)
        if url:
            lines.append(f"  └─ {url}")
    return "\n".join(lines)
