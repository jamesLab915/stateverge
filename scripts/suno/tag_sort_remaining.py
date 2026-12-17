#!/usr/bin/env python3
"""
Re-fetch all clip metadata from Suno API, identify ambient clips,
and report/move them to _remaining/ambient/ subfolder.
"""
from __future__ import annotations
import re, sys, time
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright
from suno_api_client import SunoApiClient

INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
REMAINING = INBOX / "_remaining"
PROFILE_DIR = Path.home() / "StateVerge" / "data" / "suno_browser_profile"

AMBIENT_KEYWORDS = [
    "ambient", "atmospheric", "soundscape", "drone", "textural",
    "lo-fi", "lo fi", "chillwave", "downtempo", "meditative",
    "solo piano ambient", "cinematic ambient", "electronic atmospheric",
]

def log(msg): print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

def sanitize(name): return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip()[:80]

def is_ambient(clip):
    tags = (clip.get("metadata", {}) or {}).get("tags", "") or clip.get("tags", "") or ""
    title = clip.get("title", "") or ""
    hay = (tags + " " + title).lower()
    return any(kw in hay for kw in AMBIENT_KEYWORDS)

def main():
    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        (PROFILE_DIR / name).unlink(missing_ok=True)

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR), headless=False,
            viewport={"width": 1280, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = ctx.new_page()
        log("Connecting…")
        client = SunoApiClient(page, ctx.request)
        client.bootstrap()

        log("Fetching all clips…")
        clips = client.fetch_all_clips(page_size=50)
        log(f"Total: {len(clips)}")

        ambient = [c for c in clips if is_ambient(c)]
        log(f"Ambient clips found: {len(ambient)}")

        # Create ambient subfolder
        amb_dir = REMAINING / "ambient"
        amb_dir.mkdir(exist_ok=True)

        # Match by title to files already in _remaining
        # Files are named: NNNN_Title.mp3
        remaining_files = {f.name: f for f in REMAINING.glob("*.mp3")}
        # Also build title→file map
        title_to_file: dict[str, Path] = {}
        for f in remaining_files.values():
            # strip leading NNNN_
            stem = re.sub(r"^\d{4}_", "", f.stem).lower()
            title_to_file[stem] = f

        moved = 0
        not_found = 0
        for clip in ambient:
            title = sanitize(clip.get("title", "") or "unknown")
            key = title.lower()
            src = title_to_file.get(key)
            if src and src.exists():
                dest = amb_dir / src.name
                if not dest.exists():
                    src.rename(dest)
                    moved += 1
            else:
                not_found += 1

        log(f"\nAmbient: {len(ambient)} total")
        log(f"  Moved to _remaining/ambient/: {moved}")
        log(f"  Not found in _remaining (may be in holiday folders): {not_found}")
        log(f"\nAmbient folder: {amb_dir}")
        log(f"Files in ambient/: {len(list(amb_dir.glob('*.mp3')))}")
        ctx.close()

if __name__ == "__main__":
    main()
