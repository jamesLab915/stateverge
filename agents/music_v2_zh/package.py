"""Assemble and persist StateVerge Music V2 song packages."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from agents.music_v2_zh.footage import match_footage_for_genre
from agents.music_v2_zh.song_generator import generate_batch, generate_song_package, load_config
from agents.music_v2_zh.subtitles import build_ass, write_ass

_REPO = Path(__file__).resolve().parents[2]


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def package_to_suno_entry(pkg: dict[str, Any], *, category: str) -> dict[str, Any]:
    return {
        "title": f"{category} — {pkg['title']}",
        "prompt": pkg["suno_prompt"],
        "style": f"StateVerge Music V2, Mandarin vocal, {pkg.get('genre_label_zh', '')}, professional production",
        "lyrics": pkg["lyrics"],
        "genre": pkg["genre"],
        "quotes": pkg["quotes"],
        "visual_style": pkg["visual_style"],
        "emotion": pkg["emotion"],
    }


def save_package(pkg: dict[str, Any], *, out_dir: Path | None = None) -> Path:
    cfg = load_config()
    root = out_dir or Path(str(cfg.get("cache_dir") or "/Volumes/SV_CACHE/stateverge_music_v2_zh_cache"))
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in pkg.get("track_id", "song"))
    dest = root / "packages" / safe
    dest.mkdir(parents=True, exist_ok=True)

    pkg = {**pkg, "saved_at": _utc()}
    (dest / "package.json").write_text(json.dumps(pkg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (dest / "lyrics.txt").write_text(pkg.get("lyrics", "") + "\n", encoding="utf-8")
    (dest / "quotes.txt").write_text("\n".join(pkg.get("quotes") or []) + "\n", encoding="utf-8")
    (dest / "description.txt").write_text(pkg.get("description", "") + "\n", encoding="utf-8")

    dur = float(pkg.get("duration_hint_sec") or 240)
    ass = build_ass(
        title=str(pkg.get("title") or ""),
        artist=str(pkg.get("artist") or "Fiona-SV"),
        lyrics=str(pkg.get("lyrics") or ""),
        quotes=list(pkg.get("quotes") or []),
        duration_sec=dur,
    )
    write_ass(dest / "subtitles.ass", ass)

    footage = match_footage_for_genre(str(pkg.get("genre") or "healing"), target_seconds=dur, probe=False)
    (dest / "footage_plan.json").write_text(
        json.dumps({"segments": footage, "visual_tags": pkg.get("visual_tags", [])}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return dest


def build_catalog(
    packages: list[dict[str, Any]],
    *,
    category_prefix: str = "stateverge_v2_zh",
    target_per_album: int = 20,
) -> list[dict[str, Any]]:
    """Group packages into Suno-ready album catalog entries by genre."""
    by_genre: dict[str, list[dict[str, Any]]] = {}
    for pkg in packages:
        by_genre.setdefault(str(pkg["genre"]), []).append(pkg)

    albums: list[dict[str, Any]] = []
    for gid, items in sorted(by_genre.items()):
        category = f"{category_prefix}_{gid}"
        variants = [package_to_suno_entry(p, category=category) for p in items[:target_per_album]]
        if not variants:
            continue
        albums.append({
            "category": category,
            "title": f"StateVerge V2 ZH · {items[0].get('genre_label_zh', gid)}",
            "style": variants[0]["style"],
            "prompt": variants[0]["prompt"],
            "no_vocals": False,
            "n_songs": 2,
            "wait_sec": 900,
            "target": len(variants),
            "submissions_per_round": 5,
            "submit_gap": 8,
            "batch_delay": 120,
            "prompt_variants": variants,
            "genre": gid,
        })
    return albums
