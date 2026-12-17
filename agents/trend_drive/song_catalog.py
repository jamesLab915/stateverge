"""Generate 100% differentiated instrumental song catalogs (title + Suno brief)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.trend_drive.instrumental_axes import (
    is_fully_differentiated,
    pick_instrumental_axes,
    song_title_for_slot,
    axes_to_suno_prompt,
)
from agents.trend_drive.paths import ensure_trend_drive_dirs, trend_drive_paths
from agents.trend_drive.style_brief import load_style_brief, list_style_briefs


def _brief_by_id(brief_id: str) -> dict[str, Any]:
    for p in list_style_briefs():
        b = load_style_brief(p)
        if str(b.get("id") or "").lower() == brief_id.lower():
            return b
        if str(b.get("category") or "").lower() == brief_id.lower():
            return b
    raise FileNotFoundError(f"style brief not found: {brief_id}")


def _load_ai_research() -> dict[str, Any]:
    paths = trend_drive_paths()
    candidates = [
        paths["research"] / "latest_ai_music_research.json",
        paths["research"] / "latest_research.json",
    ]
    for p in candidates:
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    return {}


def _title_templates_from_research(report: dict[str, Any]) -> list[str]:
    recs = report.get("channel_recommendations") or {}
    templates: list[str] = []
    for rec in recs.values():
        templates.extend(rec.get("suggested_title_templates") or [])
    niche = report.get("niche_scores") or {}
    for data in niche.values():
        for t in (data.get("top_titles") or [])[:4]:
            # Extract short abstract fragments from competitor titles
            m = re.search(
                r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b",
                t.replace("NIGHT DRIVE", "Night Drive"),
            )
            if m and len(m.group(1)) < 24:
                templates.append(m.group(1))
    # Default MV templates
    defaults = [
        "{song_title} · Phonk Highway · Instrumental · 4K POV",
        "{song_title} · Night Drive Phonk · Drift Mix · Instrumental",
        "{song_title} · Dark Highway Beats · Instrumental · Ferry & Skyline",
    ]
    return defaults + templates[:6]


def _next_track_index(category: str) -> int:
    paths = trend_drive_paths()
    cat_dir = paths["suno"] / category
    if not cat_dir.is_dir():
        return 1
    max_idx = 0
    for p in cat_dir.glob("*.mp3"):
        m = re.search(r"_(\d{3})\.mp3$", p.name)
        if m:
            max_idx = max(max_idx, int(m.group(1)))
    return max_idx + 1


def generate_catalog(
    brief_id: str,
    *,
    count: int = 12,
    seed: int = 20260818,
    min_axis_diff: int = 5,
    independent: bool = True,
) -> dict[str, Any]:
    """Build catalog with unique axes + song titles + Suno prompts per track."""
    brief = _brief_by_id(brief_id)
    category = str(brief.get("category") or brief_id)
    genre = str(brief.get("genre") or "phonk").split()[0].lower()
    research = _load_ai_research()
    title_templates = _title_templates_from_research(research)
    start_idx = 1 if independent else _next_track_index(category)

    tracks: list[dict[str, Any]] = []
    used_titles: set[str] = set()
    attempt = 0
    max_attempts = count * 40

    slot = 0
    while len(tracks) < count and attempt < max_attempts:
        attempt += 1
        slot += 1
        slot_seed = seed + slot * 17
        axes = pick_instrumental_axes(seed=slot_seed, slot=slot - 1)
        if not is_fully_differentiated(axes, tracks, min_diff=min_axis_diff):
            continue

        song_title = song_title_for_slot(start_idx + len(tracks), used=used_titles)
        style, prompt = axes_to_suno_prompt(axes, genre=genre)
        track_num = start_idx + len(tracks)
        out_category = f"{category}_diff" if independent else category
        track_id = f"{out_category}_{track_num:03d}"
        tpl = title_templates[len(tracks) % len(title_templates)]
        youtube_title = tpl.replace("{song_title}", song_title).replace("{duration}", "")[:100]

        tracks.append(
            {
                "slot": len(tracks) + 1,
                "track_id": track_id,
                "song_title": song_title,
                "suno_title": song_title,
                "suno_style": style,
                "suno_prompt": prompt,
                "title_hint": song_title,
                "youtube_title": youtube_title,
                "differentiation_axes": axes,
                "no_vocals": bool(brief.get("no_vocals", True)),
            }
        )

    if len(tracks) < count:
        raise RuntimeError(
            f"Could only generate {len(tracks)}/{count} fully differentiated tracks "
            f"(attempts={attempt})"
        )

    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    catalog_id = f"{brief_id}_diff_{count}_{ts}"
    return {
        "version": "trend_drive_song_catalog_v1",
        "catalog_id": catalog_id,
        "brief_id": brief.get("id") or brief_id,
        "category": category,
        "output_category": f"{category}_diff" if independent else category,
        "independent": independent,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "research_report_id": research.get("report_id"),
        "differentiation_policy": {
            "min_axis_diff": min_axis_diff,
            "axis_count": 6,
            "description": "Unique combo fingerprint; every pair differs on >= min_axis_diff axes",
        },
        "count": len(tracks),
        "tracks": tracks,
    }


def validate_catalog(catalog: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    tracks = catalog.get("tracks") or []
    policy = catalog.get("differentiation_policy") or {}
    min_diff = int(policy.get("min_axis_diff") or 5)
    seen_titles: set[str] = set()
    seen_prompts: set[str] = set()
    prior_axes: list[dict[str, Any]] = []

    for tr in tracks:
        title = str(tr.get("song_title") or "").strip()
        prompt = str(tr.get("suno_prompt") or "").strip().lower()
        if not title:
            errors.append(f"slot {tr.get('slot')}: missing song_title")
        elif title.lower() in seen_titles:
            errors.append(f"duplicate song_title: {title}")
        seen_titles.add(title.lower())

        if prompt in seen_prompts:
            errors.append(f"duplicate suno_prompt: {title}")
        seen_prompts.add(prompt)

        axes = tr.get("differentiation_axes") or {}
        if not is_fully_differentiated(axes, prior_axes, min_diff=min_diff):
            errors.append(f"axes not unique enough: {title}")
        prior_axes.append({"differentiation_axes": axes})

    return errors


def write_catalog(catalog: dict[str, Any], *, out_path: Path | None = None) -> Path:
    ensure_trend_drive_dirs()
    paths = trend_drive_paths()
    brief_id = str(catalog.get("brief_id") or "catalog")
    out = out_path or (paths["root"] / "catalog" / f"{brief_id}_{catalog.get('count', 0)}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    errs = validate_catalog(catalog)
    if errs:
        raise ValueError("Catalog validation failed:\n" + "\n".join(errs))
    out.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out


def catalog_to_suno_entry(catalog: dict[str, Any], *, independent: bool = True) -> dict[str, Any]:
    """Single Suno batch entry with one dict variant per track (100% differentiated)."""
    brief_id = catalog.get("brief_id")
    base_category = str(catalog.get("category") or "")
    category = f"{base_category}_diff" if independent else base_category
    model = "chirp-fenix"
    variants: list[dict[str, Any]] = []
    for tr in catalog.get("tracks") or []:
        variants.append(
            {
                "prompt": tr.get("suno_prompt"),
                "style": tr.get("suno_style"),
                "title": tr.get("suno_title") or tr.get("song_title"),
                "title_hint": tr.get("title_hint") or tr.get("song_title"),
                "track_id": tr.get("track_id"),
                "song_title": tr.get("song_title"),
                "youtube_title": tr.get("youtube_title"),
                "differentiation_axes": tr.get("differentiation_axes"),
            }
        )
    first = catalog.get("tracks", [{}])[0]
    return {
        "category": category,
        "style": first.get("suno_style", ""),
        "prompt": first.get("suno_prompt", ""),
        "title": first.get("song_title", category),
        "prompt_variants": variants,
        "no_vocals": True,
        "skip_lyrics_check": True,
        "model": model,
        "target": len(variants),
        "n_songs": 1,
        "wait_sec": 130,
        "submit_gap": 10,
        "trend_drive_brief_id": brief_id,
        "trend_drive_catalog_id": catalog.get("catalog_id"),
        "primary_channel": "trend_drive_mv",
        "publish_channels": ["trend_drive_mv"],
        "independent_catalog": independent,
    }


def catalog_to_suno_entries(catalog: dict[str, Any]) -> list[dict[str, Any]]:
    """Legacy: one entry per track. Prefer catalog_to_suno_entry for batch UI."""
    return [catalog_to_suno_entry(catalog)]


def write_catalog_suno_prompts(catalog: dict[str, Any], *, out_path: Path | None = None) -> Path:
    paths = trend_drive_paths()
    brief_id = str(catalog.get("brief_id") or "catalog")
    out = out_path or (paths["prompts"] / f"suno_catalog_{brief_id}.json")
    entry = catalog_to_suno_entry(catalog)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps([entry], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out
