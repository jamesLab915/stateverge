"""Build Suno catalog (300 songs) from V3 packages."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agents.music_v3_zh.generator import generate_batch, load_config


def build_suno_catalog(
    packages: list[dict[str, Any]],
    *,
    songs_per_album: int = 20,
    category_prefix: str = "sv_v3_zh",
) -> list[dict[str, Any]]:
    albums: list[dict[str, Any]] = []
    chunk: list[dict[str, Any]] = []
    album_idx = 0

    for pkg in packages:
        chunk.append(pkg)
        if len(chunk) < songs_per_album:
            continue
        genre = str(chunk[0].get("genre") or "healing")
        category = f"{category_prefix}_{genre}_{album_idx:02d}"
        variants = []
        for i, p in enumerate(chunk):
            variants.append({
                "title": f"{p['title']}",
                "prompt": p["suno_prompt"],
                "style": f"StateVerge Music V3, Mandarin vocal, {p['genre']}, {p['music_style']}, professional production",
                "lyrics": p["lyrics"],
                "quotes": p["quotes"],
                "emotion": p["emotion"],
                "scene": p["scene"],
                "thumbnail_text": p["thumbnail_text"],
            })
        albums.append({
            "category": category,
            "title": f"StateVerge V3 ZH · {genre} · {album_idx + 1}",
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
            "batch_version": "v3_zh",
            "genre": genre,
        })
        album_idx += 1
        chunk = []

    if chunk:
        genre = str(chunk[0].get("genre") or "healing")
        category = f"{category_prefix}_{genre}_{album_idx:02d}"
        variants = [{
            "title": p["title"],
            "prompt": p["suno_prompt"],
            "style": f"StateVerge Music V3, Mandarin vocal, {p['genre']}, {p['music_style']}",
            "lyrics": p["lyrics"],
            "quotes": p["quotes"],
            "emotion": p["emotion"],
            "scene": p["scene"],
        } for p in chunk]
        albums.append({
            "category": category,
            "title": f"StateVerge V3 ZH · {genre} · {album_idx + 1}",
            "style": variants[0]["style"],
            "prompt": variants[0]["prompt"],
            "no_vocals": False,
            "target": len(variants),
            "prompt_variants": variants,
            "batch_version": "v3_zh",
        })
    return albums


def write_catalog(path: Path, packages: list[dict[str, Any]]) -> Path:
    cfg = load_config()
    per = int(cfg.get("songs_per_album") or 20)
    catalog = build_suno_catalog(packages, songs_per_album=per)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path
