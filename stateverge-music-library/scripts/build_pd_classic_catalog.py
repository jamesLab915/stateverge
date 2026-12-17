#!/usr/bin/env python3
"""Build Suno catalog for StateVerge Public Domain Classic series from music_library.db."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CFG_PATH = REPO / "config" / "stateverge_public_domain_classic_v1.json"
DB_PATH = REPO / "stateverge-music-library" / "data" / "music_library.db"

BRAND_STYLE = (
    "StateVerge Music Public Domain Classic, AI reimagined cover of public domain composition, "
    "no existing recording, unique arrangement for this track only, NYC cinematic atmosphere, "
    "long-listening safe dynamics"
)


def load_config() -> dict:
    return json.loads(CFG_PATH.read_text(encoding="utf-8"))


def fetch_prompts(conn: sqlite3.Connection, series: str) -> dict[str, list[dict]]:
    rows = conn.execute(
        """
        SELECT s.title, s.composer, s.category, s.style, s.mood,
               p.version_key, p.prompt_text, p.bpm, p.has_vocals, sc.scene_key
        FROM songs s
        JOIN prompts p ON p.song_id = s.id
        LEFT JOIN song_scenes ss ON ss.song_id = s.id AND ss.priority = 1
        LEFT JOIN scenes sc ON sc.id = ss.scene_id
        WHERE s.series = ?
        ORDER BY s.title, p.version_key
        """,
        (series,),
    ).fetchall()

    by_title: dict[str, list[dict]] = {}
    for r in rows:
        title = r[0]
        by_title.setdefault(title, []).append({
            "title": title,
            "composer": r[1],
            "category": r[2],
            "style": r[3],
            "mood": r[4],
            "version_key": r[5],
            "prompt": r[6],
            "bpm": r[7],
            "has_vocals": bool(r[8]),
            "scene": r[9] or "skyline_timelapse",
        })
    return by_title


def variant_entry(song_title: str, v: dict) -> dict:
    style_line = (
        f"{BRAND_STYLE}, {v['composer']}, {v['style']}, {v['mood']}, "
        f"scene: {v['scene']}, {v['bpm']} BPM"
    )
    full_prompt = (
        f"{BRAND_STYLE}. Public domain composition by {v['composer']}. "
        f"{v['prompt']}"
    )
    return {
        "title": f"{song_title} — {v['version_key']}",
        "prompt": full_prompt,
        "style": style_line,
        "composer": v["composer"],
        "song_title": song_title,
        "version_key": v["version_key"],
        "scene": v["scene"],
        "no_vocals": not v["has_vocals"],
    }


def build_album_entry(album: dict, by_title: dict[str, list[dict]], defaults: dict) -> dict:
    variants_out: list[dict] = []
    max_variants = album.get("variants_per_song")
    for song_title in album["song_titles"]:
        song_variants = by_title.get(song_title)
        if not song_variants:
            raise ValueError(f"Missing prompts for: {song_title}")
        picked = sorted(song_variants, key=lambda x: x["version_key"])
        if max_variants is not None:
            picked = picked[: int(max_variants)]
        for v in picked:
            variants_out.append(variant_entry(song_title, v))

    n = len(variants_out)
    first = variants_out[0]
    return {
        "category": album["category"],
        "title": album["title"],
        "folder": album.get("folder") or album.get("style"),
        "style": first["style"],
        "prompt": first["prompt"],
        "no_vocals": first["no_vocals"],
        "public_domain_cover": True,
        "skip_lyrics_check": True,
        "n_songs": 1,
        "wait_sec": defaults.get("wait_sec", 900),
        "target": n,
        "submissions_per_round": min(defaults.get("submissions_per_round", 5), n),
        "submit_gap": defaults.get("submit_gap", 10),
        "batch_delay": defaults.get("batch_delay", 120),
        "chunk_size": defaults.get("chunk_size", 0),
        "prompt_variants": variants_out,
        "series_id": "stateverge_public_domain_classic",
        "batch": album.get("batch") or album.get("style"),
    }


def ensure_style_dirs(cfg: dict, catalog: list[dict]) -> list[str]:
    """Create style folders on every writable audio root."""
    created: list[str] = []
    for key in ("audio_root", "audio_root_fallback"):
        root = Path(cfg.get(key) or "")
        if not root:
            continue
        try:
            root.mkdir(parents=True, exist_ok=True)
            for album in catalog:
                folder = album.get("folder") or album["category"]
                (root / folder).mkdir(parents=True, exist_ok=True)
            created.append(str(root))
        except OSError as exc:
            print(f"Skip audio root {root}: {exc}")
    if not created:
        raise SystemExit("No writable audio root found. Mount SV_BACKUP or use SV_CACHE.")
    return created


def main() -> None:
    cfg = load_config()
    if not DB_PATH.exists():
        print(f"DB not found: {DB_PATH}", file=sys.stderr)
        raise SystemExit(1)

    conn = sqlite3.connect(DB_PATH)
    by_title = fetch_prompts(conn, cfg["db_series_key"])
    conn.close()

    defaults = cfg.get("suno_defaults") or {}
    catalog = [build_album_entry(a, by_title, defaults) for a in cfg["albums"]]

    out = Path(cfg["catalog_json"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    total = sum(a["target"] for a in catalog)
    roots = ensure_style_dirs(cfg, catalog)
    print(f"Public Domain Classic catalog: {len(catalog)} albums, {total} variants")
    print(f"Catalog → {out}")
    print(f"Audio roots → {', '.join(roots)}")
    for a in catalog:
        print(f"  {a['category']}: {a['target']} variants")


if __name__ == "__main__":
    main()
