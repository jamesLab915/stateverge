"""Review queue audit, CSV review sheet, and package completeness checks."""
from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.quality_check import _probe_json
from agents.youtube_packager import review_queue_root

REQUIRED_FILES = ("final.mp4", "thumbnail.jpg", "youtube_metadata.json", "render_report.json")
OPTIONAL_FILES = ("lyrics.txt", "inspiration_cache.json")

CSV_COLUMNS = [
    "song_slug",
    "package_status",
    "youtube_title",
    "duration_seconds",
    "resolution",
    "detected_mood",
    "lyrics_status",
    "visual_mood_match_score",
    "review_status",
    "notes",
    "scheduled_publish_at",
    "youtube_url",
    "video_id",
    "final_mp4",
    "thumbnail",
    "metadata_json",
    "render_report",
]

CSV_PRESERVE_FIELDS = (
    "review_status",
    "notes",
    "scheduled_publish_at",
    "youtube_url",
    "video_id",
)

FAILED_LOG_NAME = "_failed.json"
AUDIT_JSON_NAME = "review_audit.json"
CSV_SHEET_NAME = "review_sheet.csv"


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _iso_mtime(path: Path) -> str | None:
    if not path.is_file():
        return None
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).isoformat()
    except OSError:
        return None


def probe_video_info(video_path: Path) -> dict[str, Any]:
    """Light ffprobe read for audit — duration, resolution, codec, audio."""
    path = video_path.expanduser().resolve()
    if not path.is_file():
        return {
            "ok": False,
            "broken": True,
            "duration_seconds": None,
            "resolution": None,
            "codec": None,
            "has_audio": False,
            "error": "file missing",
        }
    try:
        data = _probe_json(path)
    except Exception as exc:
        return {
            "ok": False,
            "broken": True,
            "duration_seconds": None,
            "resolution": None,
            "codec": None,
            "has_audio": False,
            "error": str(exc),
        }

    fmt = data.get("format") or {}
    streams = data.get("streams") or []
    duration = float(fmt.get("duration") or 0.0)
    vstreams = [s for s in streams if s.get("codec_type") == "video"]
    astreams = [s for s in streams if s.get("codec_type") == "audio"]
    v = vstreams[0] if vstreams else {}
    w = int(v.get("width") or 0)
    h = int(v.get("height") or 0)
    vcodec = str(v.get("codec_name") or "").lower() or None
    has_audio = bool(astreams)
    ok = duration > 0 and has_audio and w > 0 and h > 0
    return {
        "ok": ok,
        "broken": not ok,
        "duration_seconds": round(duration, 3) if duration > 0 else None,
        "resolution": f"{w}x{h}" if w > 0 and h > 0 else None,
        "codec": vcodec,
        "has_audio": has_audio,
        "error": None if ok else "unreadable or missing duration/audio",
    }


def is_package_complete(package_dir: Path) -> bool:
    """True when all required files exist and final.mp4 has duration + audio."""
    root = package_dir.expanduser().resolve()
    if not root.is_dir():
        return False
    for name in REQUIRED_FILES:
        if not (root / name).is_file():
            return False
    probe = probe_video_info(root / "final.mp4")
    return bool(probe.get("ok"))


def _load_youtube_metadata(package_dir: Path) -> dict[str, Any]:
    meta_path = package_dir / "youtube_metadata.json"
    if not meta_path.is_file():
        return {}
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _package_timestamps(package_dir: Path) -> tuple[str | None, str | None]:
    times: list[float] = []
    for name in list(REQUIRED_FILES) + list(OPTIONAL_FILES):
        p = package_dir / name
        if p.is_file():
            try:
                times.append(p.stat().st_mtime)
            except OSError:
                pass
    if not times:
        return None, None
    return (
        datetime.fromtimestamp(min(times), tz=timezone.utc).isoformat(),
        datetime.fromtimestamp(max(times), tz=timezone.utc).isoformat(),
    )


def audit_package_dir(package_dir: Path) -> dict[str, Any]:
    """Audit one song_slug folder in the review queue."""
    root = package_dir.expanduser().resolve()
    slug = root.name
    missing = [f for f in REQUIRED_FILES if not (root / f).is_file()]
    optional_present = {f: (root / f).is_file() for f in OPTIONAL_FILES}

    yt_meta = _load_youtube_metadata(root)
    created_at, updated_at = _package_timestamps(root)

    final_mp4 = root / "final.mp4"
    probe: dict[str, Any] = {}
    if final_mp4.is_file():
        probe = probe_video_info(final_mp4)

    if missing:
        package_status = "incomplete"
    elif not probe.get("ok"):
        package_status = "broken"
    else:
        package_status = "complete"

    lyrics_status = yt_meta.get("lyrics_status")
    if lyrics_status is None:
        lyrics_status = "present" if optional_present.get("lyrics.txt") else "missing"

    return {
        "song_slug": slug,
        "package_status": package_status,
        "missing_files": missing,
        "duration_seconds": probe.get("duration_seconds"),
        "resolution": probe.get("resolution"),
        "codec": probe.get("codec"),
        "has_audio": probe.get("has_audio"),
        "thumbnail_exists": (root / "thumbnail.jpg").is_file(),
        "youtube_title": yt_meta.get("youtube_title"),
        "detected_mood": yt_meta.get("detected_mood"),
        "lyrics_status": lyrics_status,
        "visual_mood_match_score": yt_meta.get("visual_mood_match_score"),
        "created_at": created_at,
        "updated_at": updated_at,
        "optional_files": optional_present,
        "paths": {
            "final_mp4": str(final_mp4) if final_mp4.is_file() else None,
            "thumbnail": str(root / "thumbnail.jpg") if (root / "thumbnail.jpg").is_file() else None,
            "metadata_json": str(root / "youtube_metadata.json") if (root / "youtube_metadata.json").is_file() else None,
            "render_report": str(root / "render_report.json") if (root / "render_report.json").is_file() else None,
        },
    }


def scan_review_packages(review_dir: Path) -> list[Path]:
    root = review_dir.expanduser().resolve()
    if not root.is_dir():
        return []
    out: list[Path] = []
    for p in sorted(root.iterdir()):
        if not p.is_dir() or p.name.startswith("_") or p.name.startswith("."):
            continue
        out.append(p)
    return out


def run_review_audit(
    review_dir: Path,
    *,
    cfg: dict[str, Any] | None = None,
    write_csv: bool = True,
    write_json: bool = True,
) -> dict[str, Any]:
    """Scan review queue, print summary, write audit JSON + CSV sheet."""
    root = review_dir.expanduser().resolve()
    packages_dirs = scan_review_packages(root)
    packages = [audit_package_dir(d) for d in packages_dirs]

    complete = sum(1 for p in packages if p["package_status"] == "complete")
    incomplete = sum(1 for p in packages if p["package_status"] == "incomplete")
    broken = sum(1 for p in packages if p["package_status"] == "broken")
    with_lyrics = sum(1 for p in packages if p.get("lyrics_status") == "present")
    without_lyrics = len(packages) - with_lyrics

    report: dict[str, Any] = {
        "review_dir": str(root),
        "total_packages": len(packages),
        "complete": complete,
        "incomplete": incomplete,
        "broken": broken,
        "with_lyrics": with_lyrics,
        "without_lyrics": without_lyrics,
        "generated_at": _utc(),
        "packages": packages,
    }

    print(
        f"Review audit: {complete}/{len(packages)} complete, "
        f"{incomplete} incomplete, {broken} broken"
    )

    if write_json:
        audit_path = root / AUDIT_JSON_NAME
        audit_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        report["audit_json"] = str(audit_path)

    if write_csv:
        csv_path = root / CSV_SHEET_NAME
        write_review_sheet_csv(packages, csv_path)
        report["review_sheet_csv"] = str(csv_path)

    return report


def _load_existing_csv_rows(csv_path: Path) -> dict[str, dict[str, str]]:
    """Load human-edited review_status and notes keyed by song_slug."""
    if not csv_path.is_file():
        return {}
    preserved: dict[str, dict[str, str]] = {}
    try:
        with csv_path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                slug = (row.get("song_slug") or "").strip()
                if not slug:
                    continue
                preserved[slug] = {
                    field: (row.get(field) or "").strip()
                    for field in CSV_PRESERVE_FIELDS
                }
                preserved[slug]["review_status"] = (
                    preserved[slug].get("review_status") or "pending"
                ) or "pending"
    except OSError:
        return {}
    return preserved


def write_review_sheet_csv(packages: list[dict[str, Any]], csv_path: Path) -> Path:
    """Write review_sheet.csv, preserving existing review_status and notes."""
    preserved = _load_existing_csv_rows(csv_path)
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, str]] = []
    for pkg in packages:
        slug = str(pkg.get("song_slug") or "")
        prev = preserved.get(slug, {})
        paths = pkg.get("paths") or {}
        rows.append({
            "song_slug": slug,
            "package_status": str(pkg.get("package_status") or ""),
            "youtube_title": str(pkg.get("youtube_title") or ""),
            "duration_seconds": str(pkg.get("duration_seconds") or ""),
            "resolution": str(pkg.get("resolution") or ""),
            "detected_mood": str(pkg.get("detected_mood") or ""),
            "lyrics_status": str(pkg.get("lyrics_status") or ""),
            "visual_mood_match_score": str(pkg.get("visual_mood_match_score") or ""),
            "review_status": prev.get("review_status") or "pending",
            "notes": prev.get("notes") or "",
            "scheduled_publish_at": prev.get("scheduled_publish_at") or "",
            "youtube_url": prev.get("youtube_url") or "",
            "video_id": prev.get("video_id") or "",
            "final_mp4": str(paths.get("final_mp4") or ""),
            "thumbnail": str(paths.get("thumbnail") or ""),
            "metadata_json": str(paths.get("metadata_json") or ""),
            "render_report": str(paths.get("render_report") or ""),
        })

    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return csv_path


def failed_log_path(cfg: dict[str, Any] | None = None) -> Path:
    return review_queue_root(cfg or {}) / FAILED_LOG_NAME


def record_failed_package(
    *,
    song_slug: str,
    music_file: str | Path,
    error: str,
    stage: str,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Append failure entry to review queue _failed.json."""
    path = failed_log_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "song_slug": song_slug,
        "music_file": str(music_file),
        "error": error,
        "stage": stage,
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


def review_dir_from_cfg(cfg: dict[str, Any]) -> Path:
    return review_queue_root(cfg)
