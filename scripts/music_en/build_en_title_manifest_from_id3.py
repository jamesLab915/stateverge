#!/usr/bin/env python3
"""Build config/stateverge_music_en_title_manifest_extra.json from the ID3 titles inside the audio files.

The main manifest is generated from albums_en.json (v2 albums only). Songs in other folders
(e.g. the older ``stateverge_vocal_albums`` James/Fiona albums) are named ``<album>_001.mp3`` and carry
their real Suno title only in the ID3 ``title`` tag. This writes ``<album_folder>/<file> -> title`` for
them so the EN pipeline's "never ship a bare number" gate can resolve a title. Idempotent; re-run after
adding music.

    python3 scripts/music_en/build_en_title_manifest_from_id3.py ROOT [ROOT ...] [--prefix james_sv_ --prefix fiona_sv_]
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "config" / "stateverge_music_en_title_manifest_extra.json"
AUDIO_EXT = {".mp3", ".m4a", ".wav", ".flac", ".aac"}


def id3_title(path: Path) -> str:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format_tags=title", "-of", "json", str(path)],
        capture_output=True, text=True, check=False,
    ).stdout
    try:
        return str((json.loads(out).get("format", {}).get("tags") or {}).get("title") or "").strip()
    except json.JSONDecodeError:
        return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("roots", nargs="+", type=Path)
    ap.add_argument("--prefix", action="append", default=[], help="only album folders starting with this")
    a = ap.parse_args()
    existing = {}
    if OUT.is_file():
        existing = json.loads(OUT.read_text(encoding="utf-8")).get("titles", {})
    titles = dict(existing)
    missing = 0
    for root in a.roots:
        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.name.startswith("._") or p.suffix.lower() not in AUDIO_EXT:
                continue
            album = p.parent.name
            if a.prefix and not album.startswith(tuple(a.prefix)):
                continue
            t = id3_title(p)
            if not t or t.isdigit():
                missing += 1
                continue
            titles[f"{album}/{p.name}"] = {"title": t, "full_title": t, "album_title": album, "category": album}
    OUT.write_text(json.dumps({"version": "stateverge_music_en_title_manifest_extra_v1", "source": "id3",
                               "count": len(titles), "titles": titles}, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    print(f"wrote {len(titles)} titles -> {OUT} ({missing} files without a usable ID3 title)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
