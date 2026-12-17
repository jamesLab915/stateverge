#!/usr/bin/env python3
"""Classify loose (UUID-named) Suno downloads sitting at the library root into
the NYC driving BGM category folders defined in
config/stateverge_suno_music_categories_v1.json.

Each loose file carries its Suno clip id in an ffprobe "comment" tag
("made with suno; created=...; id=<uuid>"). We match that id against the
user's live Suno feed (via the same Playwright session other suno/ scripts
use) to recover the real title + style tags, then classify by keyword match
against the 11 configured categories. Files that don't confidently match any
category are left under _unclassified/ for manual review — never guessed.

Usage:
  python3 scripts/suno/classify_loose_downloads.py --dry-run
  python3 scripts/suno/classify_loose_downloads.py --apply
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright  # noqa: E402
from suno_api_client import SunoApiClient  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
CONFIG_PATH = REPO / "config" / "stateverge_suno_music_categories_v1.json"
PROFILE_DIR = REPO / "data" / "suno_browser_profile"

CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "rainy_night": ["rainy night", "rain at night", "storm"],
    "rainy_drive": ["rain", "rainy", "wet street", "drizzle"],
    "midnight_manhattan": ["midnight manhattan", "manhattan", "midtown"],
    "night_drive": ["night drive", "night ride", "late night", "midnight"],
    "blues_city": ["blues", "smoky", "saxophone", "sax"],
    "rnb": ["r&b", "rnb", "r n b", "soul groove", "neo soul"],
    "west_coast_drive": ["west coast", "california", "sunset boulevard", "highway"],
    "calm_piano": ["solo piano", "calm piano", "piano meditat", "gentle piano"],
    "evening_drive": ["evening drive", "evening", "dusk drive", "golden hour drive"],
    "skyline_ambient": ["skyline", "cityscape ambient", "aerial ambient"],
    "ferry_sunset": ["ferry", "harbor sunset", "sunset over water"],
}

FALLBACK_ORDER = [
    "rainy_night", "rainy_drive", "midnight_manhattan", "night_drive",
    "blues_city", "rnb", "west_coast_drive", "calm_piano",
    "evening_drive", "skyline_ambient", "ferry_sunset",
]


def _log(msg: str) -> None:
    print(msg, flush=True)


def _sanitize(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip()[:80] or "untitled"


def _extract_suno_id(path: Path) -> str | None:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "quiet", "-show_entries", "format_tags=comment", "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True, text=True, timeout=20,
        ).stdout
    except Exception:
        return None
    m = re.search(r"id=([a-f0-9-]{36})", out)
    return m.group(1) if m else None


def _classify(title: str, tags: str) -> str | None:
    hay = f"{title} {tags}".lower()
    for cat in FALLBACK_ORDER:
        if any(kw in hay for kw in CATEGORY_KEYWORDS[cat]):
            return cat
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="Actually move files (default: dry-run report only)")
    args = ap.parse_args()

    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    root = Path(cfg["library_roots"][0])
    valid_categories = set(cfg["categories"])

    loose_files = [p for p in root.iterdir() if p.is_file() and not p.name.startswith(".")]
    _log(f"Found {len(loose_files)} loose files at {root}")

    id_to_path: dict[str, Path] = {}
    for p in loose_files:
        sid = _extract_suno_id(p)
        if sid:
            id_to_path[sid] = p
        else:
            _log(f"  WARN: no embedded suno id in {p.name}, skipping")

    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        (PROFILE_DIR / name).unlink(missing_ok=True)

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR), headless=False,
            viewport={"width": 1280, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = ctx.new_page()
        _log("Connecting to Suno…")
        client = SunoApiClient(page, ctx.request)
        client.bootstrap()

        _log("Fetching clip metadata…")
        clips = client.fetch_all_clips(page_size=50)
        _log(f"Total clips on account: {len(clips)}")
        ctx.close()

    clips_by_id = {str(c.get("id") or ""): c for c in clips}

    plan: list[dict] = []
    for sid, path in id_to_path.items():
        clip = clips_by_id.get(sid)
        if not clip:
            plan.append({"file": path.name, "suno_id": sid, "title": None, "category": None, "reason": "id_not_found_in_feed"})
            continue
        title = str(clip.get("title") or "")
        tags = str((clip.get("metadata") or {}).get("tags") or clip.get("tags") or "")
        category = _classify(title, tags)
        plan.append({"file": path.name, "suno_id": sid, "title": title, "tags": tags, "category": category})

    _log("")
    _log("=== Classification plan ===")
    for row in plan:
        cat = row.get("category") or "_unclassified"
        _log(f"  {row['file']}  ->  {cat}   (title={row.get('title')!r})")

    if not args.apply:
        _log("")
        _log("Dry-run only. Re-run with --apply to move files.")
        return 0

    moved = 0
    for row in plan:
        src = root / row["file"]
        cat = row.get("category")
        dest_dir = root / (cat if cat in valid_categories else "_unclassified")
        dest_dir.mkdir(exist_ok=True)
        title = row.get("title") or src.stem
        dest_name = f"{_sanitize(title)}{src.suffix}"
        dest = dest_dir / dest_name
        n = 1
        while dest.exists():
            dest = dest_dir / f"{_sanitize(title)} ({n}){src.suffix}"
            n += 1
        src.rename(dest)
        moved += 1
    _log(f"Moved {moved} files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
