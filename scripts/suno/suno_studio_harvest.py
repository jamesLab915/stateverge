#!/usr/bin/env python3
"""Download songs via Suno Studio's Export -> unlock -> Download path.

This bypasses the account-level monthly download quota (confirmed live:
the normal /create workspace "Download" button hits an "Out of Downloads"
wall once the plan's monthly allowance is used, but exporting a song
through Studio and downloading it FROM ITS OWN SONG PAGE afterward shows
"You've unlocked this song. You can return and download at any time."
instead, with a real file download that succeeds).

Flow per song (all steps verified manually before encoding here):
  1. /studio -> open the "New Project" song picker -> find the title
  2. Click its "Edit in Studio" button
  3. Choose "Single-track" (free; "Multi-track" costs 50 credits for stems)
  4. Wait for "Building your project..." to clear
  5. Export -> "Full Song" -> a "Song Saved!" toast appears with "Go to Song"
  6. "Go to Song" opens a NEW TAB at /song/<id>
  7. Wait for "Preparing song for playback..." to clear
  8. Open the "..." menu -> "Download" -> format-picker modal appears,
     footer reads "You've unlocked this song." (not the quota wall)
  9. Click the modal's own "Download" button -> real file arrives
"""
from __future__ import annotations

import argparse
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import BrowserContext, Page, sync_playwright

from suno_workspace import prepare_workspace, resolve_category_dir

PROFILE_DIR = Path.home() / "StateVerge" / "data" / "suno_browser_profile"
INBOX_DIR = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")


def log(msg: str, indent: int = 0) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {'  ' * indent}{msg}", flush=True)


def _wait_gone(page: Page, needle: str, timeout_s: int = 60) -> bool:
    for _ in range(timeout_s * 2):
        if needle not in page.evaluate("() => document.body.innerText"):
            return True
        time.sleep(0.5)
    return False


def harvest_one(ctx: BrowserContext, page: Page, title: str, category: str, seq: int) -> Path | None:
    """Export+unlock+download one song by its exact title. Returns saved path or None."""
    log(f"[{title}] opening New Project picker …", indent=1)
    page.goto("https://suno.com/studio", wait_until="domcontentloaded", timeout=30_000)
    time.sleep(2)
    # /studio reopens whatever project was last open, not the picker -- the
    # picker only appears via the current project's title dropdown "New
    # Project" entry (or already showing if there's no project yet).
    try:
        page.get_by_text("New Project", exact=True).first.click(timeout=3000)
    except Exception:
        try:
            # Open the project-title dropdown in the top-left header (its
            # text is whatever project was last open, so target it by
            # position, not by its current label) then click its
            # "New Project" entry.
            page.mouse.click(180, 25)
            time.sleep(1)
            page.get_by_text("New Project", exact=True).first.click(timeout=4000)
        except Exception as e:
            log(f"[{title}] could not reach New Project picker: {e}", indent=1)
            return None
    time.sleep(1)

    try:
        search = page.locator('input[placeholder*="Search your songs"]').first
        search.click(timeout=5000)
        search.fill(title)
        time.sleep(1.5)
    except Exception as e:
        log(f"[{title}] search box not found: {e}", indent=1)
        return None

    try:
        row = page.get_by_text(title, exact=True).first
        row.wait_for(state="visible", timeout=8000)
    except Exception:
        log(f"[{title}] not found in workspace (never generated / already harvested?)", indent=1)
        return None

    try:
        page.get_by_role("button", name="Edit in Studio").first.click(timeout=8000)
    except Exception as e:
        log(f"[{title}] Edit in Studio click failed: {e}", indent=1)
        return None
    time.sleep(2)

    try:
        page.get_by_text("Single-track", exact=True).first.click(timeout=8000)
    except Exception as e:
        log(f"[{title}] Single-track click failed: {e}", indent=1)
        return None

    if not _wait_gone(page, "Building your project", timeout_s=60):
        log(f"[{title}] still building after 60s, skipping", indent=1)
        return None
    time.sleep(2)

    try:
        page.get_by_text("Export", exact=True).first.click(timeout=8000)
        time.sleep(1)
        page.get_by_text("Full Song", exact=True).first.click(timeout=8000)
    except Exception as e:
        log(f"[{title}] Export/Full Song failed: {e}", indent=1)
        return None

    try:
        loc = page.get_by_text("Go to Song", exact=True).first
        loc.wait_for(state="visible", timeout=8000)
        with ctx.expect_page(timeout=8000) as new_page_info:
            box = loc.bounding_box()
            page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        song_page = new_page_info.value
        song_page.wait_for_load_state("domcontentloaded", timeout=15_000)
    except Exception as e:
        log(f"[{title}] Go to Song / new tab failed: {e}", indent=1)
        return None

    if not _wait_gone(song_page, "Preparing song", timeout_s=90):
        log(f"[{title}] still preparing after 90s, skipping", indent=1)
        song_page.close()
        return None
    # The "Preparing song" text can clear slightly before the "..." menu's
    # own Download item becomes enabled (observed live: click resolves the
    # element but it stays disabled for a few retries right after prep
    # finishes) -- give it real settle time and retry the menu-open+click
    # a few times rather than failing on the first disabled read.
    time.sleep(5)

    saved: Path | None = None
    try:
        opened = False
        for attempt in range(4):
            song_page.mouse.click(618, 363)
            time.sleep(1)
            try:
                song_page.get_by_text("Download", exact=True).first.click(timeout=4000)
                opened = True
                break
            except Exception:
                log(f"[{title}] Download menu item not ready yet (try {attempt + 1}/4) …", indent=1)
                time.sleep(3)
        if not opened:
            raise RuntimeError("Download menu item never became clickable")
        time.sleep(1)
        with song_page.expect_download(timeout=25_000) as dl_info:
            song_page.get_by_role("button", name="Download", exact=True).last.click(timeout=6000)
        dl = dl_info.value
        cat_dir = resolve_category_dir(None, category)
        cat_dir.mkdir(parents=True, exist_ok=True)
        ext = Path(dl.suggested_filename).suffix or ".m4a"
        dest = cat_dir / f"{category}_{seq:03d}{ext}"
        dl.save_as(str(dest))
        saved = dest
        log(f"✅  {dest.name} ← {title}", indent=1)
    except Exception as e:
        log(f"[{title}] download step failed: {e}", indent=1)
    finally:
        try:
            song_page.close()
        except Exception:
            pass
    return saved


def main() -> None:
    ap = argparse.ArgumentParser(description="Harvest Suno songs via Studio export (bypasses download quota)")
    ap.add_argument("--category", required=True, help="Category name (used for output folder + filename prefix)")
    ap.add_argument("--titles-file", type=Path, help="Text file, one exact song title per line")
    ap.add_argument("--start-seq", type=int, default=None, help="Sequence number to start naming from (default: existing count + 1)")
    args = ap.parse_args()

    titles = [t.strip() for t in args.titles_file.read_text(encoding="utf-8").splitlines() if t.strip()]
    if not titles:
        log("no titles given")
        sys.exit(1)

    cat_dir = resolve_category_dir(None, args.category)
    existing = 0
    if cat_dir.exists():
        existing = len([f for f in cat_dir.iterdir() if f.suffix.lower() in {".mp3", ".wav", ".m4a"}])
    seq = args.start_seq if args.start_seq is not None else existing + 1

    log(f"harvesting {len(titles)} titles into {args.category}/ starting at seq {seq}")

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR), headless=False, viewport={"width": 1680, "height": 1000}
        )
        page = ctx.new_page()
        prepare_workspace(page, wait_sec=15)

        ok, fail = 0, 0
        for title in titles:
            saved = harvest_one(ctx, page, title, args.category, seq)
            if saved:
                ok += 1
                seq += 1
            else:
                fail += 1

        ctx.close()

    log(f"done: {ok} downloaded, {fail} failed/skipped")


if __name__ == "__main__":
    main()
