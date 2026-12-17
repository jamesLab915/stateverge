"""Strategy-driven candidate discovery — no hardcoded phonk/highway paths."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agents.music_label_agent.paths import trend_drive_root


def _load_all_catalogs(root: Path) -> list[dict[str, Any]]:
    cat_dir = root / "catalog"
    if not cat_dir.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(cat_dir.glob("*.json")):
        if p.name.startswith("._"):
            continue
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            continue
    return out


def _catalog_track_index(catalogs: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    idx: dict[str, dict[str, Any]] = {}
    for cat in catalogs:
        for tr in cat.get("tracks") or []:
            tid = tr.get("track_id")
            if tid:
                idx[tid] = {**tr, "catalog_id": cat.get("catalog_id"), "output_category": cat.get("output_category")}
    return idx


def _list_audio_dirs(root: Path) -> list[Path]:
    dirs: list[Path] = []
    for base in (root / "cache" / "audio_extend", root / "suno"):
        if not base.is_dir():
            continue
        for d in sorted(base.iterdir()):
            if d.is_dir() and not d.name.startswith("._"):
                dirs.append(d)
    return dirs


def discover_candidates(strategy: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Discover audio from agent context — catalogs + dynamic library scan."""
    root = trend_drive_root()
    meta: dict[str, Any] = {
        "source": "strategy_driven_discovery",
        "blocked_external_dependency": False,
        "legacy_template_used": False,
    }

    catalogs = _load_all_catalogs(root)
    track_idx = _catalog_track_index(catalogs)

    # Prefer catalog matching strategy output_category or newest independent catalog
    preferred_category = None
    for cat in catalogs:
        if cat.get("independent"):
            preferred_category = cat.get("output_category") or cat.get("category")
            break

    paths: list[Path] = []
    chosen_dir: Path | None = None

    for d in _list_audio_dirs(root):
        ext = sorted(p for p in d.glob("*_mv300s.mp3") if not p.name.startswith("._"))
        raw = sorted(p for p in d.glob("*.mp3") if not p.name.startswith("._"))
        pool = ext or raw
        if not pool:
            continue
        if preferred_category and d.name == preferred_category:
            paths = pool
            chosen_dir = d
            break
        if not paths:
            paths = pool
            chosen_dir = d

    if chosen_dir and ("phonk" in chosen_dir.name or "highway" in chosen_dir.name):
        meta["legacy_library_folder"] = chosen_dir.name
        if "phonk" not in str(strategy.get("genre") or "").lower():
            meta["legacy_template_used"] = True
            meta["note"] = (
                f"Audio from historical folder `{chosen_dir.name}`; "
                "strategy genre does not match folder name — rename/migrate recommended"
            )

    if not paths:
        meta["blocked_external_dependency"] = True
        meta["note"] = "No production audio found"
        return [], meta

    count = min(int(strategy.get("candidate_count") or 12), len(paths))
    count = max(min(count, 3), min(count, len(paths))) if len(paths) >= 3 else len(paths)
    paths = paths[:count]

    candidates: list[dict[str, Any]] = []
    for p in paths:
        tid = p.stem.replace("_mv300s", "")
        cm = track_idx.get(tid) or track_idx.get(p.stem) or {}
        candidates.append(
            {
                "path": p,
                "song_id": cm.get("track_id") or tid,
                "song_title": cm.get("song_title") or tid,
                "differentiation_axes": cm.get("differentiation_axes") or {},
                "youtube_title": cm.get("youtube_title"),
                "catalog_id": cm.get("catalog_id"),
                "source_folder": chosen_dir.name if chosen_dir else None,
            }
        )
    meta["candidate_paths"] = [str(c["path"]) for c in candidates]
    meta["discovery_dir"] = str(chosen_dir) if chosen_dir else None
    return candidates, meta
