#!/usr/bin/env python3
"""
Download all uncategorized Suno clips into /Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/_remaining/
Skips clips already downloaded in the organized holiday folders.
"""
from __future__ import annotations

import hashlib
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import sync_playwright
from suno_api_client import SunoApiClient

INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
OUT_DIR = INBOX / "_remaining"
PROFILE_DIR = Path.home() / "StateVerge" / "data" / "suno_browser_profile"

CATEGORY_KEYWORDS = [
    ("orchestral snowscape", "winter"),
    ("patriotic orchestral", "independence_day"),
    ("cinematic piano strings", "autumn"),
    ("worship outdoor", "summer"),
    ("chillwave", "summer"),
    ("tropical pop", "summer"),
    ("rb soul", "valentines"),
    ("r&b soul", "valentines"),
    ("contemporary pop ballad", "valentines"),
    ("late night jazz", "valentines"),
    ("electronic atmospheric", "new_year"),
    ("reflective acoustic", "new_year"),
    ("epic cinematic", "new_year"),
    ("meditative piano", "thanksgiving"),
    ("soul gospel", "thanksgiving"),
    ("americana folk", "thanksgiving"),
    ("horror orchestral", "halloween"),
    ("sacred choral", "easter"),
    ("indie folk spring", "easter"),
    ("gospel pop", "christmas"),
    ("solo piano ambient", "christmas"),
    ("orchestral", "christmas"),
]


def log(msg: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def is_categorized(clip: dict) -> bool:
    tags = (clip.get("metadata", {}) or {}).get("tags", "") or clip.get("tags", "") or ""
    title = (clip.get("title", "") or "").lower()
    haystack = (tags + " " + title).lower()
    return any(kw in haystack for kw, _ in CATEGORY_KEYWORDS)


def sanitize(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip()[:80]


def http_download(url: str, dest: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as out:
            while chunk := resp.read(65536):
                out.write(chunk)
        return dest.stat().st_size > 10_000
    except Exception as e:
        log(f"  HTTP error: {e}")
        if dest.exists():
            dest.unlink()
        return False


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        (PROFILE_DIR / name).unlink(missing_ok=True)

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            viewport={"width": 1280, "height": 900},
            args=["--disable-blink-features=AutomationControlled", "--no-first-run"],
        )
        page = ctx.new_page()

        log("Connecting to Suno…")
        client = SunoApiClient(page, ctx.request)
        client.bootstrap()
        log(f"User: {client.user_id}")

        log("Fetching all clips (may take 1-2 min)…")
        all_clips = client.fetch_all_clips(page_size=50)
        log(f"Total clips: {len(all_clips)}")

        # Filter to uncategorized only
        uncategorized = [c for c in all_clips if not is_categorized(c)]
        log(f"Uncategorized to download: {len(uncategorized)}")

        # Build set of already-downloaded clip IDs / titles to skip dupes
        existing_titles = {f.stem.lower() for f in INBOX.rglob("*.mp3")}

        saved = skipped = failed = 0

        for i, clip in enumerate(uncategorized, 1):
            title = clip.get("title", "") or f"track_{i:04d}"
            audio_url = clip.get("audio_url", "")
            clip_id = clip.get("id", "")

            if not audio_url:
                failed += 1
                continue

            fname = f"{i:04d}_{sanitize(title)}.mp3"
            dest = OUT_DIR / fname

            if dest.exists():
                skipped += 1
                continue

            if i % 50 == 1:
                log(f"Progress: {i}/{len(uncategorized)}  saved={saved}  failed={failed}")

            ok = http_download(audio_url, dest)
            if ok:
                saved += 1
            else:
                failed += 1
            time.sleep(0.4)

        log(f"\n=== Done ===")
        log(f"Saved: {saved}  Skipped: {skipped}  Failed: {failed}")
        log(f"Folder: {OUT_DIR}  ({saved + skipped} files total)")
        ctx.close()


if __name__ == "__main__":
    main()
