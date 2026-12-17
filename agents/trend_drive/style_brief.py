"""Style brief → Suno prompt entries (Phase 1: hand-authored briefs)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from agents.trend_drive.paths import REPO_STYLE_BRIEFS, ensure_trend_drive_dirs, trend_drive_paths


def _brief_dirs() -> list[Path]:
    paths = trend_drive_paths()
    dirs = [paths["style_briefs"], REPO_STYLE_BRIEFS]
    seen: list[Path] = []
    for d in dirs:
        if d.is_dir() and d not in seen:
            seen.append(d)
    return seen


def list_style_briefs() -> list[Path]:
    found: dict[str, Path] = {}
    # HDD runtime briefs override repo templates with the same filename.
    for d in reversed(_brief_dirs()):
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.json")):
            if p.name.startswith("._"):
                continue
            found[p.name] = p
    return [found[k] for k in sorted(found)]


def load_style_brief(path: Path | str) -> dict[str, Any]:
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"style brief must be a JSON object: {path}")
    return data


def brief_to_suno_entry(brief: dict[str, Any]) -> dict[str, Any]:
    genre = str(brief.get("genre") or brief.get("id") or "trend_drive").strip()
    category = str(brief.get("category") or genre.replace(" ", "_").lower())[:48]
    style = str(brief.get("suno_style") or brief.get("style") or "").strip()
    prompt = str(brief.get("suno_prompt") or brief.get("prompt") or style).strip()
    title = str(brief.get("title") or genre.title())[:80]
    no_vocals = bool(brief.get("no_vocals", True))
    model = str(brief.get("model") or os.environ.get("SUNO_MODEL", "chirp-v4")).strip()
    entry = {
        "category": category,
        "style": style or prompt[:120],
        "prompt": prompt,
        "title": title,
        "no_vocals": no_vocals,
        "skip_lyrics_check": no_vocals,
        "model": model,
        "target": int(brief.get("target") or brief.get("n_songs", 2) * 2),
        "n_songs": int(brief.get("n_songs") or 2),
        "wait_sec": int(brief.get("wait_sec") or 130),
        "trend_drive_brief_id": brief.get("id") or category,
        "primary_channel": brief.get("primary_channel") or (brief.get("publish_channels") or [None])[0],
        "publish_channels": brief.get("publish_channels") or [],
    }
    if brief.get("prompt_variants"):
        entry["prompt_variants"] = brief["prompt_variants"]
    return entry


def write_suno_prompts_file(
    *,
    out_path: Path | None = None,
    brief_paths: list[Path] | None = None,
) -> Path:
    ensure_trend_drive_dirs()
    out = out_path or (trend_drive_paths()["prompts"] / "suno_prompts.json")
    paths = brief_paths or list_style_briefs()
    entries = [brief_to_suno_entry(load_style_brief(p)) for p in paths]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out
