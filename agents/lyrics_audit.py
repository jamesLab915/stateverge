"""Audit sidecar lyrics coverage for StateVerge Light music library."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agents.lyrics_library import resolve_lyrics_for_music, scan_audio_files
from agents.lyrics_loader import LYRICS_EXTS, find_lyrics_sidecar

LYRICS_PRIORITY = (".srt", ".lrc", ".txt")


def audit_song(music_file: Path, *, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    lyrics_path, source = resolve_lyrics_for_music(music_file, cfg)
    sidecar = find_lyrics_sidecar(music_file)
    has_lyrics = lyrics_path is not None
    return {
        "music_file": str(music_file.resolve()),
        "filename": music_file.name,
        "has_lyrics": has_lyrics,
        "has_sidecar": sidecar is not None,
        "has_library": source == "library",
        "lyrics_file": str(lyrics_path) if lyrics_path else None,
        "lyrics_format": lyrics_path.suffix.lstrip(".").lower() if lyrics_path else None,
        "lyrics_source": source,
        "lyrics_status": "present" if has_lyrics else "missing",
    }


def audit_music_dir(music_dir: Path, *, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    songs = scan_audio_files(music_dir)
    items = [audit_song(s, cfg=cfg) for s in songs]
    with_lyrics = sum(1 for i in items if i["has_lyrics"])
    without = len(items) - with_lyrics
    total = len(items)
    coverage = round((with_lyrics / total * 100.0), 2) if total else 0.0
    return {
        "music_dir": str(music_dir.expanduser().resolve()),
        "total_songs": total,
        "with_lyrics": with_lyrics,
        "without_lyrics": without,
        "coverage_percent": coverage,
        "songs": items,
        "missing": [i for i in items if not i["has_lyrics"]],
    }


def run_lyrics_audit(
    music_dir: Path,
    *,
    cfg: dict[str, Any] | None = None,
    report_path: Path | None = None,
    print_summary: bool = True,
) -> dict[str, Any]:
    report = audit_music_dir(music_dir, cfg=cfg)
    if report_path:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        report["report_path"] = str(report_path)

    if print_summary:
        sidecar_count = sum(1 for i in report["songs"] if i.get("has_sidecar"))
        library_count = sum(1 for i in report["songs"] if i.get("has_library"))
        print(
            f"Lyrics audit: {report['with_lyrics']}/{report['total_songs']} "
            f"({report['coverage_percent']}%) have lyrics "
            f"(sidecar={sidecar_count}, library={library_count})"
        )
        if report["without_lyrics"]:
            print(f"  Missing lyrics: {report['without_lyrics']} tracks")
    return report
