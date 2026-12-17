"""Schedule approved review packages for daily YouTube publishing."""
from __future__ import annotations

import csv
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from agents.review_audit import CSV_COLUMNS, audit_package_dir, scan_review_packages
from agents.youtube_packager import review_queue_root
from agents.youtube_uploader import (
    MUSIC_CATEGORY_ID,
    REQUIRED_PACKAGE_FILES,
    _load_youtube_client,
    _load_youtube_metadata,
    _normalize_tags,
    _package_paths,
    _upload_thumbnail,
    is_already_uploaded,
    load_review_sheet_rows,
    review_sheet_path,
)

SCHEDULE_REGISTRY_NAME = "schedule_registry.json"
SCHEDULE_FAILED_NAME = "_schedule_failed.json"
DEFAULT_TIMEZONE = "America/New_York"
DEFAULT_TIMES = "08:00,14:00,20:00"
DEFAULT_DAILY_LIMIT = 3
TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")

SCHEDULE_BLOCKED_STATUSES = frozenset({
    "pending",
    "rejected",
    "scheduled",
    "already_uploaded",
})

RESCHEDULE_UPLOAD_STATUSES = frozenset({
    "uploaded_private",
    "uploaded_unlisted",
})


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def schedule_registry_path(cfg: dict[str, Any] | None = None) -> Path:
    return review_queue_root(cfg or {}) / SCHEDULE_REGISTRY_NAME


def schedule_failed_path(cfg: dict[str, Any] | None = None) -> Path:
    return review_queue_root(cfg or {}) / SCHEDULE_FAILED_NAME


def load_schedule_registry(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    path = schedule_registry_path(cfg)
    if not path.is_file():
        return {"schedules": [], "updated_at": _utc()}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data.get("schedules"), list):
            data["schedules"] = []
        return data
    except (json.JSONDecodeError, OSError):
        return {"schedules": [], "updated_at": _utc()}


def save_schedule_registry(data: dict[str, Any], cfg: dict[str, Any] | None = None) -> Path:
    path = schedule_registry_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = _utc()
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def is_already_scheduled(song_slug: str, cfg: dict[str, Any] | None = None) -> bool:
    reg = load_schedule_registry(cfg)
    for entry in reg.get("schedules") or []:
        if entry.get("song_slug") == song_slug and entry.get("schedule_status") in (
            "scheduled",
            "active",
        ):
            return True
    return False


def parse_times(times_str: str, daily_limit: int) -> list[str]:
    """Parse and validate HH:MM slot list; count must equal daily_limit."""
    raw = [t.strip() for t in (times_str or DEFAULT_TIMES).split(",") if t.strip()]
    if len(raw) != daily_limit:
        raise ValueError(
            f"Expected exactly {daily_limit} times (got {len(raw)}). "
            f"Use --times with {daily_limit} comma-separated HH:MM values."
        )
    out: list[str] = []
    for t in raw:
        m = TIME_RE.match(t)
        if not m:
            raise ValueError(f"Invalid time '{t}'. Use HH:MM format (e.g. 08:00).")
        hour, minute = int(m.group(1)), int(m.group(2))
        out.append(f"{hour:02d}:{minute:02d}")
    return out


def default_start_date(tz_name: str = DEFAULT_TIMEZONE) -> date:
    """Tomorrow in the configured timezone."""
    tz = ZoneInfo(tz_name)
    now_local = datetime.now(tz)
    return (now_local + timedelta(days=1)).date()


def parse_start_date(value: str | None, tz_name: str = DEFAULT_TIMEZONE) -> date:
    if not value:
        return default_start_date(tz_name)
    try:
        return date.fromisoformat(value.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid --start-date '{value}'. Use YYYY-MM-DD.") from exc


def to_youtube_publish_at(dt_utc: datetime) -> str:
    """RFC 3339 UTC string for YouTube publishAt."""
    dt = dt_utc.astimezone(timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def build_schedule_slots(
    eligible: list[dict[str, Any]],
    *,
    daily_limit: int,
    times: list[str],
    start_date: date,
    tz_name: str,
) -> list[dict[str, Any]]:
    """Assign each eligible package to a day/time slot."""
    tz = ZoneInfo(tz_name)
    plan: list[dict[str, Any]] = []
    for idx, item in enumerate(eligible):
        day_offset = idx // daily_limit
        slot_idx = idx % daily_limit
        slot_time = times[slot_idx]
        hour, minute = (int(x) for x in slot_time.split(":"))
        local_day = start_date + timedelta(days=day_offset)
        dt_local = datetime(local_day.year, local_day.month, local_day.day, hour, minute, tzinfo=tz)
        dt_utc = dt_local.astimezone(timezone.utc)
        plan.append({
            **item,
            "date": local_day.isoformat(),
            "time": slot_time,
            "slot": slot_time,
            "day_offset": day_offset,
            "timezone": tz_name,
            "scheduled_publish_at": dt_utc.isoformat(),
            "scheduled_publish_at_youtube": to_youtube_publish_at(dt_utc),
        })
    return plan


def evaluate_schedule_eligibility(
    package_dir: Path,
    *,
    cfg: dict[str, Any],
    review_rows: dict[str, dict[str, str]] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Eligibility for scheduling (approved + complete only)."""
    slug = package_dir.name
    sheet = review_rows if review_rows is not None else load_review_sheet_rows(cfg)
    row = sheet.get(slug, {})
    review_status = (row.get("review_status") or "pending").strip().lower()

    audit = audit_package_dir(package_dir)
    missing = [f for f in REQUIRED_PACKAGE_FILES if not (package_dir / f).is_file()]

    if review_status in SCHEDULE_BLOCKED_STATUSES:
        return {
            "song_slug": slug,
            "eligible": False,
            "reason": f"review_status={review_status}",
            "review_status": review_status,
            "package_status": audit.get("package_status"),
        }

    if review_status in RESCHEDULE_UPLOAD_STATUSES:
        video_id = (row.get("video_id") or "").strip()
        if not video_id:
            return {
                "song_slug": slug,
                "eligible": False,
                "reason": "uploaded_missing_video_id",
                "review_status": review_status,
                "package_status": audit.get("package_status"),
            }
        if audit.get("package_status") != "complete":
            return {
                "song_slug": slug,
                "eligible": False,
                "reason": f"package_{audit.get('package_status')}",
                "review_status": review_status,
                "package_status": audit.get("package_status"),
                "missing_files": missing,
            }
        if missing:
            return {
                "song_slug": slug,
                "eligible": False,
                "reason": f"missing_files:{','.join(missing)}",
                "review_status": review_status,
                "package_status": audit.get("package_status"),
                "missing_files": missing,
            }
        if not force and is_already_scheduled(slug, cfg):
            return {
                "song_slug": slug,
                "eligible": False,
                "reason": "already_scheduled",
                "review_status": review_status,
                "package_status": audit.get("package_status"),
            }
        yt_meta = _load_youtube_metadata(package_dir)
        paths = _package_paths(package_dir)
        return {
            "song_slug": slug,
            "eligible": True,
            "reason": "reschedule_existing_upload",
            "review_status": review_status,
            "package_status": audit.get("package_status"),
            "youtube_title": yt_meta.get("youtube_title") or slug,
            "video_id": video_id,
            "youtube_url": (row.get("youtube_url") or "").strip() or f"https://www.youtube.com/watch?v={video_id}",
            "schedule_mode": "existing",
            "final_mp4": str(paths["final_mp4"]),
            "thumbnail": str(paths["thumbnail"]),
            "metadata_json": str(paths["metadata_json"]),
            "render_report": str(paths["render_report"]),
        }

    if review_status != "approved":
        return {
            "song_slug": slug,
            "eligible": False,
            "reason": f"review_status={review_status or 'pending'}",
            "review_status": review_status or "pending",
            "package_status": audit.get("package_status"),
        }
    if audit.get("package_status") != "complete":
        return {
            "song_slug": slug,
            "eligible": False,
            "reason": f"package_{audit.get('package_status')}",
            "review_status": review_status,
            "package_status": audit.get("package_status"),
            "missing_files": missing,
        }
    if missing:
        return {
            "song_slug": slug,
            "eligible": False,
            "reason": f"missing_files:{','.join(missing)}",
            "review_status": review_status,
            "package_status": audit.get("package_status"),
            "missing_files": missing,
        }
    if not force and (is_already_scheduled(slug, cfg) or is_already_uploaded(slug, cfg)):
        reason = "already_scheduled" if is_already_scheduled(slug, cfg) else "already_uploaded"
        return {
            "song_slug": slug,
            "eligible": False,
            "reason": reason,
            "review_status": review_status,
            "package_status": audit.get("package_status"),
        }

    yt_meta = _load_youtube_metadata(package_dir)
    paths = _package_paths(package_dir)
    return {
        "song_slug": slug,
        "eligible": True,
        "reason": "approved_complete",
        "review_status": review_status,
        "package_status": audit.get("package_status"),
        "youtube_title": yt_meta.get("youtube_title") or slug,
        "final_mp4": str(paths["final_mp4"]),
        "thumbnail": str(paths["thumbnail"]),
        "metadata_json": str(paths["metadata_json"]),
        "render_report": str(paths["render_report"]),
    }


def scan_schedule_candidates(
    *,
    cfg: dict[str, Any],
    review_dir: Path | None = None,
    force: bool = False,
) -> dict[str, Any]:
    root = (review_dir or review_queue_root(cfg)).expanduser().resolve()
    sheet = load_review_sheet_rows(cfg)
    packages_found: list[str] = []
    eligible: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    for pkg_dir in scan_review_packages(root):
        packages_found.append(pkg_dir.name)
        verdict = evaluate_schedule_eligibility(pkg_dir, cfg=cfg, review_rows=sheet, force=force)
        if verdict.get("eligible"):
            eligible.append(verdict)
        else:
            skipped.append(verdict)

    return {
        "review_dir": str(root),
        "packages_found": packages_found,
        "eligible": eligible,
        "skipped": skipped,
        "eligible_count": len(eligible),
        "skipped_count": len(skipped),
    }


def record_schedule_failure(
    *,
    song_slug: str,
    stage: str,
    error: str,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    path = schedule_failed_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "song_slug": song_slug,
        "stage": stage,
        "error": error,
        "timestamp": _utc(),
    }
    data: dict[str, Any] = {"failures": [], "updated_at": _utc()}
    if path.is_file():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(existing.get("failures"), list):
                data["failures"] = existing["failures"]
        except (json.JSONDecodeError, OSError):
            pass
    data["failures"].append(entry)
    data["updated_at"] = _utc()
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return entry


def _review_sheet_fieldnames(existing: list[str] | None) -> list[str]:
    merged = list(existing or [])
    for col in CSV_COLUMNS:
        if col not in merged:
            merged.append(col)
    return merged


def update_review_sheet_scheduled(
    song_slug: str,
    *,
    scheduled_publish_at: str,
    youtube_url: str,
    video_id: str,
    cfg: dict[str, Any] | None = None,
) -> None:
    """Mark package scheduled; preserve notes and other columns."""
    path = review_sheet_path(cfg)
    if not path.is_file():
        return
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            fieldnames = _review_sheet_fieldnames(reader.fieldnames)
            rows = list(reader)
    except OSError:
        return

    updated = False
    for row in rows:
        if (row.get("song_slug") or "").strip() == song_slug:
            row["review_status"] = "scheduled"
            row["scheduled_publish_at"] = scheduled_publish_at
            row["youtube_url"] = youtube_url
            row["video_id"] = video_id
            updated = True
            break

    if not updated:
        return

    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _upload_scheduled_video(
    youtube: Any,
    *,
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    publish_at: str,
    category_id: str,
) -> str:
    from googleapiclient.http import MediaFileUpload

    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags[:30],
            "categoryId": str(category_id),
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": publish_at,
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(str(video_path), chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        _, response = request.next_chunk()
    video_id = str((response or {}).get("id") or "")
    if not video_id:
        raise RuntimeError("YouTube scheduled upload returned empty video id")
    return video_id


def _schedule_existing_video(youtube: Any, *, video_id: str, publish_at: str) -> str:
    """Set publishAt on an already-uploaded private video (no re-upload)."""
    youtube.videos().update(
        part="status",
        body={
            "id": video_id,
            "status": {
                "privacyStatus": "private",
                "publishAt": publish_at,
                "selfDeclaredMadeForKids": False,
            },
        },
    ).execute()
    return video_id


def schedule_one_package(
    package_dir: Path,
    *,
    slot_plan: dict[str, Any],
    cfg: dict[str, Any],
    dry_run: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    slug = package_dir.name
    verdict = evaluate_schedule_eligibility(package_dir, cfg=cfg, force=force)
    if not verdict.get("eligible"):
        return {"status": "skipped", "song_slug": slug, **verdict}

    yt_meta = _load_youtube_metadata(package_dir)
    paths = _package_paths(package_dir)
    title = str(yt_meta.get("youtube_title") or verdict.get("youtube_title") or slug)
    description = str(yt_meta.get("youtube_description") or "")
    tags = _normalize_tags(yt_meta.get("youtube_tags"))
    category_id = str(cfg.get("youtube_category_id") or MUSIC_CATEGORY_ID)
    publish_at = str(slot_plan.get("scheduled_publish_at_youtube") or "")

    plan = {
        "status": "dry_run",
        "song_slug": slug,
        "youtube_title": title,
        "privacy": "private_until_schedule",
        "publish_at": publish_at,
        "scheduled_publish_at": slot_plan.get("scheduled_publish_at"),
        "date": slot_plan.get("date"),
        "time": slot_plan.get("time"),
        "slot": slot_plan.get("slot"),
        "timezone": slot_plan.get("timezone"),
        "video_path": str(paths["final_mp4"]),
        "thumbnail_path": str(paths["thumbnail"]),
    }
    if dry_run:
        plan["schedule_mode"] = verdict.get("schedule_mode") or "upload"
        if verdict.get("video_id"):
            plan["video_id"] = verdict["video_id"]
        return plan

    try:
        youtube = _load_youtube_client(cfg)
        existing_id = str(verdict.get("video_id") or "").strip()
        if verdict.get("schedule_mode") == "existing" and existing_id:
            video_id = _schedule_existing_video(
                youtube,
                video_id=existing_id,
                publish_at=publish_at,
            )
        else:
            video_id = _upload_scheduled_video(
                youtube,
                video_path=paths["final_mp4"],
                title=title,
                description=description,
                tags=tags,
                publish_at=publish_at,
                category_id=category_id,
            )
        thumb_error = None
        try:
            _upload_thumbnail(youtube, video_id, paths["thumbnail"])
        except Exception as exc:
            thumb_error = str(exc)

        youtube_url = f"https://www.youtube.com/watch?v={video_id}"
        reg = load_schedule_registry(cfg)
        reg_entry = {
            "song_slug": slug,
            "video_id": video_id,
            "youtube_url": youtube_url,
            "scheduled_publish_at": slot_plan.get("scheduled_publish_at"),
            "timezone": slot_plan.get("timezone"),
            "slot": slot_plan.get("slot"),
            "title": title,
            "upload_status": "scheduled",
            "schedule_status": "scheduled",
            "created_at": _utc(),
        }
        schedules = [s for s in reg.get("schedules") or [] if s.get("song_slug") != slug]
        schedules.append(reg_entry)
        reg["schedules"] = schedules
        save_schedule_registry(reg, cfg)

        update_review_sheet_scheduled(
            slug,
            scheduled_publish_at=str(slot_plan.get("scheduled_publish_at") or ""),
            youtube_url=youtube_url,
            video_id=video_id,
            cfg=cfg,
        )

        return {
            "status": "scheduled",
            "song_slug": slug,
            "video_id": video_id,
            "youtube_url": youtube_url,
            "title": title,
            "publish_at": publish_at,
            "scheduled_publish_at": slot_plan.get("scheduled_publish_at"),
            "date": slot_plan.get("date"),
            "time": slot_plan.get("time"),
            "thumbnail_uploaded": thumb_error is None,
            "thumbnail_error": thumb_error,
            "registry_entry": reg_entry,
        }
    except Exception as exc:
        record_schedule_failure(song_slug=slug, stage="schedule", error=str(exc), cfg=cfg)
        return {
            "status": "failed",
            "song_slug": slug,
            "error": str(exc),
            "stage": "schedule",
        }


def schedule_approved(
    *,
    cfg: dict[str, Any],
    daily_limit: int = DEFAULT_DAILY_LIMIT,
    limit: int | None = None,
    times_str: str = DEFAULT_TIMES,
    timezone_name: str = DEFAULT_TIMEZONE,
    start_date: str | None = None,
    privacy_mode: str = "private_until_schedule",
    review_dir: Path | None = None,
    dry_run: bool = False,
    force: bool = False,
    fail_fast: bool = False,
) -> dict[str, Any]:
    """Schedule approved packages across daily time slots (never immediate publish)."""
    if privacy_mode not in ("private_until_schedule", "private"):
        raise ValueError("Scheduling only supports private_until_schedule mode.")

    times = parse_times(times_str, daily_limit)
    tz_name = timezone_name or DEFAULT_TIMEZONE
    start = parse_start_date(start_date, tz_name)

    scan = scan_schedule_candidates(cfg=cfg, review_dir=review_dir, force=force)
    max_items = limit if limit is not None else len(scan["eligible"])
    eligible = scan["eligible"][:max_items]
    slot_plans = build_schedule_slots(
        eligible,
        daily_limit=daily_limit,
        times=times,
        start_date=start,
        tz_name=tz_name,
    )

    root = (review_dir or review_queue_root(cfg)).expanduser().resolve()
    results: list[dict[str, Any]] = []
    scheduled_count = 0

    for slot_plan in slot_plans:
        slug = slot_plan["song_slug"]
        pkg_dir = root / slug
        res = schedule_one_package(
            pkg_dir,
            slot_plan=slot_plan,
            cfg=cfg,
            dry_run=dry_run,
            force=force,
        )
        results.append(res)
        if res.get("status") == "scheduled":
            scheduled_count += 1
        elif res.get("status") == "failed" and fail_fast:
            break

    days_spanned = (len(slot_plans) + daily_limit - 1) // daily_limit if slot_plans else 0

    report = {
        "privacy_mode": privacy_mode,
        "dry_run": dry_run,
        "force": force,
        "daily_limit": daily_limit,
        "limit": limit,
        "times": times,
        "timezone": tz_name,
        "start_date": start.isoformat(),
        "days_spanned": days_spanned,
        "packages_found": len(scan["packages_found"]),
        "eligible_count": scan["eligible_count"],
        "skipped": scan["skipped"],
        "planned_schedule": [
            {
                "song_slug": p.get("song_slug"),
                "date": p.get("date"),
                "time": p.get("time"),
                "title": p.get("youtube_title"),
                "scheduled_publish_at": p.get("scheduled_publish_at"),
            }
            for p in slot_plans
        ],
        "attempted": len(slot_plans),
        "scheduled_count": scheduled_count,
        "failed_count": sum(1 for r in results if r.get("status") == "failed"),
        "results": results,
        "generated_at": _utc(),
    }

    if dry_run:
        print(
            f"Schedule dry-run: {scan['eligible_count']} eligible, "
            f"{scan['skipped_count']} skipped, planning {len(slot_plans)} across {days_spanned} day(s)"
        )
    else:
        print(
            f"Schedule complete: {scheduled_count}/{len(slot_plans)} scheduled "
            f"from {start.isoformat()} ({tz_name})"
        )

    return report
