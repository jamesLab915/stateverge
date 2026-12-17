#!/usr/bin/env python3
"""Build Suno catalog + library manifest for StateVerge Music Overnight Ambient series."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from overnight_ambient_lib import (
    build_catalog_from_batches,
    build_manifest,
    category_for_volume,
    load_config,
    volume_index_from_batch_id,
)

SCRIPT_DIR = Path(__file__).parent


def main() -> None:
    cfg = load_config()
    library_root = Path(str(cfg.get("library_root") or "")).expanduser()
    batches_dir = library_root / str(cfg.get("batches_dir") or "batches")
    if not batches_dir.is_dir():
        print(f"batches dir missing: {batches_dir}", file=sys.stderr)
        raise SystemExit(1)

    batch_paths = sorted(batches_dir.glob("overnight_batch_*.json"))
    if not batch_paths:
        print(f"no batch files in {batches_dir}", file=sys.stderr)
        raise SystemExit(1)

    try:
        catalog = build_catalog_from_batches(batch_paths)
    except ValueError as exc:
        print(f"validation failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc

    catalog_path = Path(str(cfg.get("catalog_json") or SCRIPT_DIR / "stateverge_overnight_ambient_catalog.json"))
    catalog_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    manifest = build_manifest(catalog, cfg=cfg)
    manifest_path = library_root / str(cfg.get("manifest_json") or "manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    audio_root = Path(str(cfg.get("audio_root") or "")).expanduser()
    audio_fallback = Path(str(cfg.get("audio_root_fallback") or "")).expanduser()
    for root in (audio_root, audio_fallback):
        root.mkdir(parents=True, exist_ok=True)
        for album in catalog:
            batch_id = str(album.get("source_batch_id") or "")
            vol = volume_index_from_batch_id(batch_id)
            cat = category_for_volume(vol, cfg=cfg)
            (root / cat).mkdir(parents=True, exist_ok=True)

    (audio_root / "manifest.json").write_text(
        json.dumps(
            {
                "series_id": cfg.get("series_id"),
                "catalog_json": str(catalog_path),
                "library_manifest": str(manifest_path),
                "album_categories": [a["category"] for a in catalog],
                "total_songs": manifest.get("total_songs_catalogued"),
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    print(f"Overnight Ambient catalog: {len(catalog)} volume(s), {manifest['total_songs_catalogued']} songs")
    print(f"Catalog → {catalog_path}")
    print(f"Manifest → {manifest_path}")
    print(f"Audio root → {audio_root}")


if __name__ == "__main__":
    main()
