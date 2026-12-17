#!/usr/bin/env python3
"""Remove duplicate MP3s within each holiday inbox folder.

Holiday variants may intentionally share the same audio MD5 across albums
(e.g. christmas_a vs christmas_b same song plan). Never dedupe across folders.
Skip renumber when slug-named manifest files are present.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts/suno"))

from suno_dedup import file_md5, renumber_category, save_ledger

INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
ARCHIVE = REPO / "data/suno_cleanup_archive"
SKIP_DIRS = {"sv_hope_test", "_orphan", "_align_staging"}


def _slug_named(category: str, cat_dir: Path) -> bool:
    pat = re.compile(rf"^{re.escape(category)}_\d{{2}}_.+", re.IGNORECASE)
    return any(pat.match(p.name) for p in cat_dir.glob("*.mp3"))


def main() -> int:
    deleted: list[str] = []
    kept_total = 0
    renumbered: dict[str, int] = {}

    for cat_dir in sorted(d for d in INBOX.iterdir() if d.is_dir() and d.name not in SKIP_DIRS):
        category = cat_dir.name
        by_md5: dict[str, list[Path]] = {}
        for mp3 in sorted(cat_dir.glob("*.mp3")):
            if mp3.name.startswith("._"):
                continue
            try:
                digest = file_md5(mp3)
            except OSError:
                continue
            by_md5.setdefault(digest, []).append(mp3)

        for paths in by_md5.values():
            keep = paths[0]
            kept_total += 1
            for dup in paths[1:]:
                deleted.append(str(dup))
                dup.unlink(missing_ok=True)

        if _slug_named(category, cat_dir):
            continue
        n = len(renumber_category(cat_dir, category))
        if n:
            renumbered[category] = n

    save_ledger(INBOX)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    manifest = ARCHIVE / f"dedup_{ts}.json"
    manifest.write_text(
        json.dumps(
            {
                "timestamp": ts,
                "deleted": deleted,
                "kept_unique": kept_total,
                "renumbered": renumbered,
            },
            indent=2,
        )
        + "\n"
    )

    print(f"unique_md5={kept_total}  deleted_duplicates={len(deleted)}")
    for cat, n in sorted(renumbered.items()):
        print(f"  {cat}: {n} tracks")
    print(f"manifest: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
