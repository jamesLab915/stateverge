"""Lyrics library builder — import, index, and resolve lyrics assets."""
from __future__ import annotations

import csv
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.lyrics_loader import LYRICS_EXTS, find_lyrics_sidecar
from agents.registry import AUDIO_EXTS
from agents.lyrics_validator import validate_lyrics_file
from agents.mood_matcher import detect_mood
from agents.music_titles import pick_song_title, slugify
from agents.youtube_packager import review_queue_root

MISSING_CSV_COLUMNS = [
    "song_slug",
    "song_title",
    "music_file",
    "folder",
    "lyrics_exists",
    "lyrics_file",
    "status",
    "notes",
]

REPORT_CSV_COLUMNS = [
    "song_slug",
    "song_title",
    "music_file",
    "folder",
    "album",
    "mood",
    "has_sidecar",
    "has_library",
    "lyrics_file",
    "lyrics_source",
    "lyrics_valid",
    "status",
]


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def scan_audio_files(music_dir: Path) -> list[Path]:
    root = music_dir.expanduser().resolve()
    if not root.is_dir():
        return []
    out: list[Path] = []
    for p in root.rglob("*"):
        if not p.is_file() or p.name.startswith("._"):
            continue
        if p.suffix.lower() in AUDIO_EXTS:
            out.append(p)
    return sorted(out)


def lyrics_library_root(cfg: dict[str, Any] | None = None) -> Path:
    if cfg and cfg.get("lyrics_library_dir"):
        return Path(str(cfg["lyrics_library_dir"]))
    return Path("/Volumes/SV_CACHE/stateverge_lyrics_library")


def lyrics_index_path(cfg: dict[str, Any] | None = None) -> Path:
    if cfg and cfg.get("lyrics_library_index"):
        return Path(str(cfg["lyrics_library_index"]))
    return lyrics_library_root(cfg) / "lyrics_library_index.json"


def missing_lyrics_csv_path(cfg: dict[str, Any] | None = None) -> Path:
    if cfg and cfg.get("missing_lyrics_csv"):
        return Path(str(cfg["missing_lyrics_csv"]))
    return review_queue_root(cfg or {}) / "missing_lyrics.csv"


def lyrics_report_json_path(cfg: dict[str, Any] | None = None) -> Path:
    if cfg and cfg.get("lyrics_report_json"):
        return Path(str(cfg["lyrics_report_json"]))
    return review_queue_root(cfg or {}) / "lyrics_report.json"


def lyrics_report_csv_path(cfg: dict[str, Any] | None = None) -> Path:
    if cfg and cfg.get("lyrics_report_csv"):
        return Path(str(cfg["lyrics_report_csv"]))
    return review_queue_root(cfg or {}) / "lyrics_report.csv"


def _letter_bucket(slug: str) -> str:
    if not slug:
        return "0"
    ch = slug[0].upper()
    return ch if ch.isalpha() else "0"


def library_dest_for_slug(slug: str, ext: str, cfg: dict[str, Any] | None = None) -> Path:
    return lyrics_library_root(cfg) / _letter_bucket(slug) / f"{slug}{ext}"


def song_slug_for_music(music_file: Path) -> str:
    return slugify(pick_song_title(music_file))


def load_lyrics_index(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    path = lyrics_index_path(cfg)
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_lyrics_index(index: dict[str, Any], cfg: dict[str, Any] | None = None) -> Path:
    root = lyrics_library_root(cfg)
    root.mkdir(parents=True, exist_ok=True)
    path = lyrics_index_path(cfg)
    path.write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def find_lyrics_in_library(music_file: Path, cfg: dict[str, Any] | None = None) -> Path | None:
    """Lookup lyrics from library index by song slug."""
    slug = song_slug_for_music(music_file)
    index = load_lyrics_index(cfg)
    entry = index.get(slug)
    if not entry:
        return None
    lib_path = entry.get("lyrics_file")
    if not lib_path:
        return None
    p = Path(str(lib_path))
    if p.is_file():
        return p
    # Fallback: reconstruct from slug + ext
    for ext in LYRICS_EXTS:
        candidate = library_dest_for_slug(slug, ext, cfg)
        if candidate.is_file():
            return candidate
    return None


def resolve_lyrics_for_music(music_file: Path, cfg: dict[str, Any] | None = None) -> tuple[Path | None, str]:
    """
    Priority: sidecar next to music → lyrics library → none.
    Returns (path, source) where source is sidecar | library | none.
    """
    sidecar = find_lyrics_sidecar(music_file)
    if sidecar is not None:
        return sidecar, "sidecar"
    library = find_lyrics_in_library(music_file, cfg)
    if library is not None:
        return library, "library"
    return None, "none"


def _album_name(music_file: Path, music_dir: Path) -> str:
    try:
        rel = music_file.resolve().relative_to(music_dir.resolve())
        parts = rel.parts
        return parts[0] if len(parts) > 1 else music_file.parent.name
    except ValueError:
        return music_file.parent.name


def _inspect_track(music_file: Path, music_dir: Path, cfg: dict[str, Any] | None) -> dict[str, Any]:
    slug = song_slug_for_music(music_file)
    title = pick_song_title(music_file)
    sidecar = find_lyrics_sidecar(music_file)
    library = find_lyrics_in_library(music_file, cfg)
    resolved, source = resolve_lyrics_for_music(music_file, cfg)
    validation = validate_lyrics_file(resolved) if resolved else {"valid": False, "line_count": 0}

    return {
        "song_slug": slug,
        "song_title": title,
        "music_file": str(music_file.resolve()),
        "folder": music_file.parent.name,
        "album": _album_name(music_file, music_dir),
        "mood": detect_mood(music_file).get("mood"),
        "has_sidecar": sidecar is not None,
        "has_library": library is not None,
        "lyrics_file": str(resolved) if resolved else None,
        "lyrics_source": source,
        "lyrics_exists": resolved is not None,
        "lyrics_valid": bool(validation.get("valid")),
        "lyrics_line_count": int(validation.get("line_count") or 0),
        "status": "found" if resolved else "missing",
    }


def _load_preserved_csv_notes(csv_path: Path) -> dict[str, dict[str, str]]:
    if not csv_path.is_file():
        return {}
    preserved: dict[str, dict[str, str]] = {}
    try:
        with csv_path.open(newline="", encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                slug = (row.get("song_slug") or "").strip()
                if not slug:
                    continue
                preserved[slug] = {
                    "status": (row.get("status") or "").strip(),
                    "notes": (row.get("notes") or "").strip(),
                }
    except OSError:
        return {}
    return preserved


def _copy_if_absent(src: Path, dest: Path) -> bool:
    """Copy src to dest only if dest does not exist. Returns True if copied."""
    if dest.is_file():
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    return True


def build_missing_lyrics_csv(
    music_dir: Path,
    *,
    cfg: dict[str, Any] | None = None,
    csv_path: Path | None = None,
) -> Path:
    """Scan library and write missing_lyrics.csv."""
    root = music_dir.expanduser().resolve()
    out_path = csv_path or missing_lyrics_csv_path(cfg)
    preserved = _load_preserved_csv_notes(out_path)
    tracks = scan_audio_files(root)

    rows: list[dict[str, str]] = []
    for music in tracks:
        info = _inspect_track(music, root, cfg)
        slug = info["song_slug"]
        prev = preserved.get(slug, {})
        exists = info["lyrics_exists"]
        default_status = "found" if exists else "missing"
        rows.append({
            "song_slug": slug,
            "song_title": info["song_title"],
            "music_file": info["music_file"],
            "folder": info["folder"],
            "lyrics_exists": "true" if exists else "false",
            "lyrics_file": info["lyrics_file"] or "",
            "status": prev.get("status") or default_status,
            "notes": prev.get("notes") or "",
        })

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=MISSING_CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return out_path


def run_lyrics_build(music_dir: Path, *, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build missing lyrics report and ensure library directory exists."""
    root = music_dir.expanduser().resolve()
    lib_root = lyrics_library_root(cfg)
    lib_root.mkdir(parents=True, exist_ok=True)
    for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
        (lib_root / letter).mkdir(exist_ok=True)
    (lib_root / "0").mkdir(exist_ok=True)

    tracks = scan_audio_files(root)
    items = [_inspect_track(m, root, cfg) for m in tracks]
    with_lyrics = sum(1 for i in items if i["lyrics_exists"])
    total = len(items)
    coverage = round((with_lyrics / total * 100.0), 2) if total else 0.0

    csv_path = build_missing_lyrics_csv(root, cfg=cfg)

    print(
        f"Lyrics build: {with_lyrics}/{total} ({coverage}%) tracks have lyrics "
        f"(sidecar or library)"
    )
    print(f"  Missing lyrics CSV: {csv_path}")

    return {
        "music_dir": str(root),
        "lyrics_library_dir": str(lib_root),
        "total_tracks": total,
        "tracks_with_lyrics": with_lyrics,
        "tracks_without_lyrics": total - with_lyrics,
        "coverage_percent": coverage,
        "missing_lyrics_csv": str(csv_path),
        "generated_at": _utc(),
        "tracks": items,
    }


def import_lyrics_from_library(
    music_dir: Path,
    *,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Import existing sidecar lyrics into lyrics library (copy only, no overwrite)."""
    root = music_dir.expanduser().resolve()
    index = load_lyrics_index(cfg)
    imported = 0
    skipped = 0
    invalid = 0
    details: list[dict[str, Any]] = []

    for music in scan_audio_files(root):
        sidecar = find_lyrics_sidecar(music)
        if sidecar is None:
            continue
        validation = validate_lyrics_file(sidecar)
        slug = song_slug_for_music(music)
        ext = sidecar.suffix.lower()
        dest = library_dest_for_slug(slug, ext, cfg)

        if not validation.get("valid"):
            invalid += 1
            details.append({
                "song_slug": slug,
                "status": "invalid",
                "source_file": str(sidecar),
                "errors": validation.get("errors"),
            })
            continue

        copied = _copy_if_absent(sidecar, dest)
        if copied or dest.is_file():
            index[slug] = {
                "lyrics_file": str(dest),
                "source_file": str(sidecar),
                "imported_at": _utc(),
                "music_file": str(music.resolve()),
                "format": validation.get("format"),
                "line_count": validation.get("line_count"),
            }
            if copied:
                imported += 1
                details.append({"song_slug": slug, "status": "imported", "lyrics_file": str(dest)})
            else:
                skipped += 1
                details.append({"song_slug": slug, "status": "already_in_library", "lyrics_file": str(dest)})
        else:
            skipped += 1

    index_path = save_lyrics_index(index, cfg)
    print(f"Lyrics import: {imported} imported, {skipped} skipped, {invalid} invalid")
    print(f"  Index: {index_path}")

    return {
        "music_dir": str(root),
        "imported": imported,
        "skipped": skipped,
        "invalid": invalid,
        "index_path": str(index_path),
        "index_count": len(index),
        "details": details,
        "generated_at": _utc(),
    }


def add_lyrics(
    *,
    music_file: Path,
    lyrics_file: Path,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and copy lyrics to library + sidecar (never overwrite existing)."""
    music = music_file.expanduser().resolve()
    lyrics = lyrics_file.expanduser().resolve()
    if not music.is_file():
        return {"status": "error", "errors": ["music file not found"]}

    validation = validate_lyrics_file(lyrics)
    if not validation.get("valid"):
        return {"status": "error", "validation": validation, "errors": validation.get("errors")}

    slug = song_slug_for_music(music)
    ext = lyrics.suffix.lower()
    lib_dest = library_dest_for_slug(slug, ext, cfg)
    sidecar_dest = music.with_suffix(ext)

    copied_library = _copy_if_absent(lyrics, lib_dest)
    copied_sidecar = _copy_if_absent(lyrics, sidecar_dest)

    index = load_lyrics_index(cfg)
    index[slug] = {
        "lyrics_file": str(lib_dest if lib_dest.is_file() else sidecar_dest),
        "source_file": str(lyrics),
        "imported_at": _utc(),
        "music_file": str(music),
        "format": validation.get("format"),
        "line_count": validation.get("line_count"),
        "added_manually": True,
    }
    if lib_dest.is_file():
        index[slug]["lyrics_file"] = str(lib_dest)
    index_path = save_lyrics_index(index, cfg)

    return {
        "status": "ok",
        "song_slug": slug,
        "song_title": pick_song_title(music),
        "validation": validation,
        "copied_to_library": copied_library,
        "copied_to_sidecar": copied_sidecar,
        "library_file": str(lib_dest) if lib_dest.is_file() else None,
        "sidecar_file": str(sidecar_dest) if sidecar_dest.is_file() else None,
        "index_path": str(index_path),
        "lyrics_library_enabled": True,
        "lyrics_imported": True,
        "lyrics_valid": True,
        "lyrics_line_count": validation.get("line_count"),
    }


def _breakdown(items: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        label = str(item.get(key) or "unknown")
        groups.setdefault(label, []).append(item)
    out: dict[str, dict[str, Any]] = {}
    for label, group in sorted(groups.items()):
        total = len(group)
        with_lyrics = sum(1 for g in group if g.get("lyrics_exists"))
        out[label] = {
            "total_tracks": total,
            "tracks_with_lyrics": with_lyrics,
            "tracks_without_lyrics": total - with_lyrics,
            "coverage_percent": round((with_lyrics / total * 100.0), 2) if total else 0.0,
        }
    return out


def run_lyrics_report(
    music_dir: Path,
    *,
    cfg: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Full coverage report — console, JSON, and CSV."""
    root = music_dir.expanduser().resolve()
    tracks = scan_audio_files(root)
    items = [_inspect_track(m, root, cfg) for m in tracks]
    total = len(items)
    with_lyrics = sum(1 for i in items if i["lyrics_exists"])
    without = total - with_lyrics
    coverage = round((with_lyrics / total * 100.0), 2) if total else 0.0

    report: dict[str, Any] = {
        "music_dir": str(root),
        "total_tracks": total,
        "tracks_with_lyrics": with_lyrics,
        "tracks_without_lyrics": without,
        "coverage_percent": coverage,
        "breakdown_by_folder": _breakdown(items, "folder"),
        "breakdown_by_album": _breakdown(items, "album"),
        "breakdown_by_mood": _breakdown(items, "mood"),
        "generated_at": _utc(),
        "tracks": items,
    }

    json_path = lyrics_report_json_path(cfg)
    csv_path = lyrics_report_csv_path(cfg)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=REPORT_CSV_COLUMNS)
        writer.writeheader()
        for item in items:
            writer.writerow({
                "song_slug": item["song_slug"],
                "song_title": item["song_title"],
                "music_file": item["music_file"],
                "folder": item["folder"],
                "album": item["album"],
                "mood": item.get("mood") or "",
                "has_sidecar": "true" if item["has_sidecar"] else "false",
                "has_library": "true" if item["has_library"] else "false",
                "lyrics_file": item["lyrics_file"] or "",
                "lyrics_source": item["lyrics_source"],
                "lyrics_valid": "true" if item["lyrics_valid"] else "false",
                "status": item["status"],
            })

    report["report_json"] = str(json_path)
    report["report_csv"] = str(csv_path)
    report["lyrics_coverage_snapshot"] = coverage

    print(
        f"Lyrics report: {with_lyrics}/{total} ({coverage}%) "
        f"— sidecar or library"
    )
    print(f"  JSON: {json_path}")
    print(f"  CSV: {csv_path}")

    return report


def coverage_snapshot(music_dir: Path, *, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Lightweight coverage metrics for registry snapshots."""
    root = music_dir.expanduser().resolve()
    tracks = scan_audio_files(root)
    items = [_inspect_track(m, root, cfg) for m in tracks]
    total = len(items)
    with_lyrics = sum(1 for i in items if i["lyrics_exists"])
    return {
        "total_tracks": total,
        "tracks_with_lyrics": with_lyrics,
        "tracks_without_lyrics": total - with_lyrics,
        "coverage_percent": round((with_lyrics / total * 100.0), 2) if total else 0.0,
    }
