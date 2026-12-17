"""YouTube uploader for approved review packages. Default visibility is public."""
from __future__ import annotations

import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.review_audit import (
    CSV_COLUMNS,
    CSV_SHEET_NAME,
    audit_package_dir,
    scan_review_packages,
)
from agents.youtube_packager import review_queue_root

UPLOAD_REGISTRY_NAME = "upload_registry.json"
UPLOAD_FAILED_NAME = "_upload_failed.json"

ALLOWED_PRIVACY = frozenset({"private", "unlisted", "public"})
BLOCKED_REVIEW_STATUSES = frozenset({
    "pending",
    "rejected",
    "scheduled",
    "uploaded_private",
    "uploaded_unlisted",
    "already_uploaded",
})
REQUIRED_PACKAGE_FILES = (
    "final.mp4",
    "thumbnail.jpg",
    "youtube_metadata.json",
    "render_report.json",
)
MUSIC_CATEGORY_ID = "10"
YOUTUBE_SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/youtube.force-ssl",
]
def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def upload_registry_path(cfg: dict[str, Any] | None = None) -> Path:
    return review_queue_root(cfg or {}) / UPLOAD_REGISTRY_NAME


def upload_failed_path(cfg: dict[str, Any] | None = None) -> Path:
    return review_queue_root(cfg or {}) / UPLOAD_FAILED_NAME


def review_sheet_path(cfg: dict[str, Any] | None = None) -> Path:
    return review_queue_root(cfg or {}) / CSV_SHEET_NAME


def validate_privacy(privacy: str) -> str:
    """Return normalized privacy. Public is the default for new uploads."""
    priv = (privacy or "public").strip().lower()
    if priv not in ALLOWED_PRIVACY:
        raise ValueError(f"Invalid privacy '{privacy}'. Use public, private, or unlisted.")
    return priv


def _token_path(cfg: dict[str, Any]) -> Path:
    env = os.environ.get("STATEVERGE_YOUTUBE_TOKEN")
    if env:
        return Path(env).expanduser().resolve()
    return Path(str(cfg.get("youtube_token_path") or "")).expanduser().resolve()


def _client_secrets_path(cfg: dict[str, Any]) -> Path:
    return Path(
        str(cfg.get("youtube_client_secrets") or "")
    ).expanduser().resolve()


def load_upload_registry(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    path = upload_registry_path(cfg)
    if not path.is_file():
        return {"uploads": [], "updated_at": _utc()}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data.get("uploads"), list):
            data["uploads"] = []
        return data
    except (json.JSONDecodeError, OSError):
        return {"uploads": [], "updated_at": _utc()}


def save_upload_registry(data: dict[str, Any], cfg: dict[str, Any] | None = None) -> Path:
    path = upload_registry_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = _utc()
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def is_already_uploaded(song_slug: str, cfg: dict[str, Any] | None = None) -> bool:
    reg = load_upload_registry(cfg)
    for entry in reg.get("uploads") or []:
        if entry.get("song_slug") == song_slug and entry.get("upload_status") == "uploaded":
            return True
    return False


def load_review_sheet_rows(cfg: dict[str, Any] | None = None) -> dict[str, dict[str, str]]:
    """Load review_sheet.csv keyed by song_slug."""
    path = review_sheet_path(cfg)
    rows: dict[str, dict[str, str]] = {}
    if not path.is_file():
        return rows
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                slug = (row.get("song_slug") or "").strip()
                if slug:
                    rows[slug] = dict(row)
    except OSError:
        pass
    return rows


def update_review_sheet_upload_status(
    song_slug: str,
    *,
    review_status: str,
    cfg: dict[str, Any] | None = None,
) -> None:
    """Set review_status after upload; preserve notes and other columns."""
    path = review_sheet_path(cfg)
    if not path.is_file():
        return
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            fieldnames = reader.fieldnames or list(CSV_COLUMNS)
            rows = list(reader)
    except OSError:
        return

    updated = False
    for row in rows:
        if (row.get("song_slug") or "").strip() == song_slug:
            row["review_status"] = review_status
            updated = True
            break

    if not updated:
        return

    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def record_upload_failure(
    *,
    song_slug: str,
    stage: str,
    error: str,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    path = upload_failed_path(cfg)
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


def _normalize_tags(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [str(t).strip() for t in raw if str(t).strip()][:30]
    if isinstance(raw, str):
        return [t.strip() for t in raw.replace(";", ",").split(",") if t.strip()][:30]
    return []


def _load_youtube_metadata(package_dir: Path) -> dict[str, Any]:
    meta_path = package_dir / "youtube_metadata.json"
    if not meta_path.is_file():
        return {}
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _package_paths(package_dir: Path) -> dict[str, Path]:
    return {
        "final_mp4": package_dir / "final.mp4",
        "thumbnail": package_dir / "thumbnail.jpg",
        "metadata_json": package_dir / "youtube_metadata.json",
        "render_report": package_dir / "render_report.json",
    }


def evaluate_upload_eligibility(
    package_dir: Path,
    *,
    cfg: dict[str, Any],
    review_rows: dict[str, dict[str, str]] | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Return eligibility verdict for one review package."""
    slug = package_dir.name
    sheet = review_rows if review_rows is not None else load_review_sheet_rows(cfg)
    row = sheet.get(slug, {})
    review_status = (row.get("review_status") or "pending").strip().lower()

    audit = audit_package_dir(package_dir)
    paths = _package_paths(package_dir)
    missing = [f for f in REQUIRED_PACKAGE_FILES if not (package_dir / f).is_file()]

    if review_status in BLOCKED_REVIEW_STATUSES:
        return {
            "song_slug": slug,
            "eligible": False,
            "reason": f"review_status={review_status}",
            "review_status": review_status,
            "package_status": audit.get("package_status"),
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
    if not force and is_already_uploaded(slug, cfg):
        return {
            "song_slug": slug,
            "eligible": False,
            "reason": "already_uploaded",
            "review_status": review_status,
            "package_status": audit.get("package_status"),
        }

    yt_meta = _load_youtube_metadata(package_dir)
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


def scan_upload_candidates(
    *,
    cfg: dict[str, Any],
    review_dir: Path | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Scan review queue and classify packages for upload."""
    root = (review_dir or review_queue_root(cfg)).expanduser().resolve()
    sheet = load_review_sheet_rows(cfg)
    packages_found: list[str] = []
    eligible: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    for pkg_dir in scan_review_packages(root):
        packages_found.append(pkg_dir.name)
        verdict = evaluate_upload_eligibility(pkg_dir, cfg=cfg, review_rows=sheet, force=force)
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


def _load_youtube_client(cfg: dict[str, Any]) -> Any:
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError(
            "Missing Google API libraries. Install: pip install -r requirements-youtube.txt"
        ) from exc

    token_path = _token_path(cfg)
    if not token_path.is_file():
        raise FileNotFoundError(
            f"YouTube token not found: {token_path}. "
            "Run: python3 scripts/nyc_auto/youtube_auth_music.py"
        )

    creds = Credentials.from_authorized_user_file(str(token_path), YOUTUBE_SCOPES)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    if not creds.valid:
        raise RuntimeError("Invalid YouTube OAuth token. Re-run youtube_auth_music.py")

    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _upload_video(
    youtube: Any,
    *,
    video_path: Path,
    title: str,
    description: str,
    tags: list[str],
    privacy: str,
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
            "privacyStatus": privacy,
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
        raise RuntimeError("YouTube upload returned empty video id")
    return video_id


def _upload_thumbnail(youtube: Any, video_id: str, thumb_path: Path) -> None:
    from googleapiclient.http import MediaFileUpload

    media = MediaFileUpload(str(thumb_path), mimetype="image/jpeg")
    youtube.thumbnails().set(videoId=video_id, media_body=media).execute()


def upload_one_package(
    package_dir: Path,
    *,
    cfg: dict[str, Any],
    privacy: str = "public",
    dry_run: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    """Upload a single approved review package."""
    priv = validate_privacy(privacy)
    slug = package_dir.name
    verdict = evaluate_upload_eligibility(package_dir, cfg=cfg, force=force)
    if not verdict.get("eligible"):
        return {"status": "skipped", "song_slug": slug, **verdict}

    yt_meta = _load_youtube_metadata(package_dir)
    paths = _package_paths(package_dir)
    title = str(yt_meta.get("youtube_title") or verdict.get("youtube_title") or slug)
    description = str(yt_meta.get("youtube_description") or "")
    tags = _normalize_tags(yt_meta.get("youtube_tags"))
    category_id = str(cfg.get("youtube_category_id") or MUSIC_CATEGORY_ID)

    plan = {
        "status": "dry_run",
        "song_slug": slug,
        "youtube_title": title,
        "privacy": priv,
        "video_path": str(paths["final_mp4"]),
        "thumbnail_path": str(paths["thumbnail"]),
        "tags_count": len(tags),
        "category_id": category_id,
    }
    if dry_run:
        return plan

    try:
        youtube = _load_youtube_client(cfg)
        video_id = _upload_video(
            youtube,
            video_path=paths["final_mp4"],
            title=title,
            description=description,
            tags=tags,
            privacy=priv,
            category_id=category_id,
        )
        thumb_error = None
        try:
            _upload_thumbnail(youtube, video_id, paths["thumbnail"])
        except Exception as exc:
            thumb_error = str(exc)

        youtube_url = f"https://www.youtube.com/watch?v={video_id}"
        uploaded_status = "uploaded_unlisted" if priv == "unlisted" else "uploaded_private"

        reg = load_upload_registry(cfg)
        reg_entry = {
            "song_slug": slug,
            "video_id": video_id,
            "youtube_url": youtube_url,
            "privacy": priv,
            "uploaded_at": _utc(),
            "title": title,
            "final_mp4": str(paths["final_mp4"]),
            "thumbnail": str(paths["thumbnail"]),
            "metadata_json": str(paths["metadata_json"]),
            "upload_status": "uploaded",
        }
        uploads = [u for u in reg.get("uploads") or [] if u.get("song_slug") != slug]
        uploads.append(reg_entry)
        reg["uploads"] = uploads
        save_upload_registry(reg, cfg)

        update_review_sheet_upload_status(slug, review_status=uploaded_status, cfg=cfg)

        result = {
            "status": "uploaded",
            "song_slug": slug,
            "video_id": video_id,
            "youtube_url": youtube_url,
            "privacy": priv,
            "title": title,
            "thumbnail_uploaded": thumb_error is None,
            "thumbnail_error": thumb_error,
            "registry_entry": reg_entry,
        }
        return result
    except Exception as exc:
        record_upload_failure(song_slug=slug, stage="upload", error=str(exc), cfg=cfg)
        return {
            "status": "failed",
            "song_slug": slug,
            "error": str(exc),
            "stage": "upload",
        }


def upload_approved(
    *,
    cfg: dict[str, Any],
    privacy: str = "public",
    review_dir: Path | None = None,
    limit: int | None = None,
    dry_run: bool = False,
    force: bool = False,
    fail_fast: bool = False,
) -> dict[str, Any]:
    """Upload approved review packages. New uploads are public."""
    priv = validate_privacy(privacy)
    scan = scan_upload_candidates(cfg=cfg, review_dir=review_dir, force=force)
    targets = scan["eligible"][: limit if limit is not None else len(scan["eligible"])]
    root = (review_dir or review_queue_root(cfg)).expanduser().resolve()

    results: list[dict[str, Any]] = []
    uploaded_count = 0

    for target in targets:
        slug = target["song_slug"]
        pkg_dir = root / slug
        res = upload_one_package(
            pkg_dir,
            cfg=cfg,
            privacy=priv,
            dry_run=dry_run,
            force=force,
        )
        results.append(res)
        if res.get("status") == "uploaded":
            uploaded_count += 1
        elif res.get("status") == "failed":
            if fail_fast:
                break

    report = {
        "privacy": priv,
        "dry_run": dry_run,
        "force": force,
        "packages_found": len(scan["packages_found"]),
        "eligible_count": scan["eligible_count"],
        "skipped": scan["skipped"],
        "attempted": len(targets),
        "uploaded_count": uploaded_count,
        "failed_count": sum(1 for r in results if r.get("status") == "failed"),
        "results": results,
        "generated_at": _utc(),
    }

    if dry_run:
        print(
            f"Upload dry-run: {scan['eligible_count']} eligible, "
            f"{scan['skipped_count']} skipped, attempting {len(targets)}"
        )
    else:
        print(f"Upload complete: {uploaded_count}/{len(targets)} uploaded ({priv})")

    return report
