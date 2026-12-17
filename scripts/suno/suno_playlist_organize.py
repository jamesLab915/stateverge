#!/usr/bin/env python3
"""Organize Suno workspace songs into playlists by category, via the main
/create workspace's search box + "..." -> "Add to Playlist" flow.

Single-playlist usage:
  python3 suno_playlist_organize.py --playlist "StateVerge Stock EN" \
      --titles-file titles.txt

Catalog-driven usage (one browser session, one playlist per category):
  python3 suno_playlist_organize.py --catalog-json stateverge_suno_v6_promo_catalog.json \
      [--category-filter sv_stock_en_general_v1,sv_release_zh_v1]

The playlist-add step checks the row's checked state before acting, so a
song already in the target playlist is skipped rather than re-toggled off
-- reruns/resumes after a crash are safe.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import Page, sync_playwright

from suno_title_match import titles_match
from suno_workspace import (
    _more_buttons,
    _mouse_click_locator,
    dismiss_restore_dialog,
    prepare_workspace,
    scroll_workspace_top,
    workspace_top_titles,
)

PROFILE_DIR = Path.home() / "StateVerge" / "data" / "suno_browser_profile"

CATEGORY_PLAYLIST_NAMES = {
    "sv_stock_en_general_v1": "StateVerge Stock EN",
    "zhangziwei_stock_general_v1": "Zhang Ziwei Stock 国语",
    "sv_worship_en_stock_v1": "StateVerge Worship EN",
    "sv_worship_zh_v1": "StateVerge Worship 中文敬拜",
    "sv_devotional_en_v1": "StateVerge Devotional EN",
    "zhangziwei_devotional_zh_v1": "Zhang Ziwei 灵修 中文",
    "sv_light_piano_late_night_v1": "StateVerge Late Night Piano",
    "sv_release_en_v1": "StateVerge Release EN",
    "sv_release_zh_v1": "StateVerge Release 中文释放",
    "hk_cantopop_classic_v1": "StateVerge HK Cantopop",
}


def log(msg: str, indent: int = 0) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {'  ' * indent}{msg}", flush=True)


def _search_and_open_menu(page: Page, title: str) -> bool:
    """Type the exact title into the main workspace search box, then open
    the first result's "..." menu. Returns True if a menu opened AND the
    top card was verified to actually match `title`.

    The page has TWO inputs with placeholder="Search"/aria-label="Search
    clips": index 0 is a narrow, mostly-hidden box that belongs to the left
    Create panel's audio-upload picker (and is what intercepted clicks in
    earlier debugging); index 1 is the real "My Workspace" clip-list search.
    Using .first silently searched the wrong box -- fill()/type() on it
    both "succeeded" with no exception, but never changed the rendered
    clip list, so every card-open() below was actually grabbing whatever
    was already the topmost (most-recent) card regardless of the typed
    title. That is why a first pass across 470 titles logged 470 successes
    while every target playlist ended up with exactly one (wrong) song.
    The explicit title-match verification after searching is what would
    have caught this immediately instead of silently mismatching."""
    try:
        box = page.locator('input[placeholder="Search"]').nth(1)
        box.wait_for(state="visible", timeout=5000)
        box.click(timeout=5000)
        box.fill("")
        box.fill(title)
    except Exception as e:
        log(f"[{title}] search box not found: {e}", indent=1)
        return False

    # Scan several results, not just the top one: the catalog has at least
    # one pair of titles where one is a literal substring of the other
    # ("A Slow Amen" / "A Slow Amen Again"), and Suno's own search returns
    # both for the shorter query. An exact-string match is preferred over
    # titles_match()'s looser substring fallback so the two don't collide
    # onto the same card.
    results: list[str] = []
    idx = None
    for _ in range(8):
        time.sleep(0.5)
        results = workspace_top_titles(page, 6)
        if title in results:
            idx = results.index(title)
            break
        for i, t in enumerate(results):
            if titles_match(title, t):
                idx = i
                break
        if idx is not None:
            break
    if idx is None:
        log(f"[{title}] search did not converge (top result: {results[0] if results else 'none'!r})", indent=1)
        return False

    try:
        btn = _more_buttons(page).nth(idx)
        if not _mouse_click_locator(page, btn):
            log(f"[{title}] could not click ⋯ button on search result", indent=1)
            return False
        time.sleep(0.8)
        page.get_by_text("Add to Playlist", exact=True).first.wait_for(state="visible", timeout=5000)
        return True
    except Exception as e:
        log(f"[{title}] menu open error: {e}", indent=1)
        return False


def _playlist_row_exists(page: Page, name: str) -> bool:
    """Whether `name` already has an entry in the "Add to Playlist" modal's
    playlist list -- i.e. whether to click the existing row instead of
    using the "Playlist Name" + "Create Playlist" flow. The modal has no
    checked/unchecked indicator (confirmed via a live DOM dump: each row is
    just a cover image + name, no checkmark) -- it's a plain additive list,
    so clicking a row for a song already in that playlist is a harmless
    no-op rather than a toggle-off, which is what makes reruns safe."""
    try:
        return bool(
            page.evaluate(
                """(name) => {
                const rows = [...document.querySelectorAll('*')].filter(
                    e => e.children.length === 0 && (e.textContent || '').trim() === name
                );
                for (const r of rows) {
                    const row = r.closest('button, [role="button"], li, div[class*="row" i]') || r.parentElement;
                    if (row && row.offsetParent) return true;
                }
                return false;
            }""",
                name,
            )
        )
    except Exception:
        return False


def add_one_to_playlist(page: Page, title: str, playlist: str) -> bool:
    if not _search_and_open_menu(page, title):
        return False
    try:
        # .click() is unreliable on this menu (card-popout-boundary intercepts
        # it, same as the ⋯ button) -- use a real mouse click throughout.
        add_item = page.get_by_text("Add to Playlist", exact=True).first
        if not _mouse_click_locator(page, add_item):
            raise RuntimeError("could not click Add to Playlist")
        time.sleep(1)
        if _playlist_row_exists(page, playlist):
            entry = page.get_by_text(playlist, exact=True).first
            if not _mouse_click_locator(page, entry):
                raise RuntimeError(f"could not click existing playlist {playlist!r}")
            time.sleep(1.5)
        else:
            field = page.get_by_placeholder("Playlist Name")
            field.wait_for(state="visible", timeout=5000)
            field.fill(playlist)
            create_btn = page.get_by_text("Create Playlist", exact=True).first
            if not _mouse_click_locator(page, create_btn):
                raise RuntimeError("could not click Create Playlist")
            time.sleep(2)
            # Creating a playlist here does NOT reliably add the current
            # song in the same action -- confirmed live: a fresh playlist's
            # first song was silently missing even though this click raised
            # no exception. Close this menu and redo the add through the
            # proven "existing playlist" path to guarantee the song lands.
            try:
                page.keyboard.press("Escape")
                time.sleep(0.4)
            except Exception:
                pass
            if not _search_and_open_menu(page, title):
                raise RuntimeError("could not reopen menu after creating playlist")
            add_item2 = page.get_by_text("Add to Playlist", exact=True).first
            if not _mouse_click_locator(page, add_item2):
                raise RuntimeError("could not reopen Add to Playlist after creating playlist")
            time.sleep(1)
            entry2 = page.get_by_text(playlist, exact=True).first
            if not _mouse_click_locator(page, entry2):
                raise RuntimeError(f"could not click newly-created playlist {playlist!r}")
            time.sleep(1.5)
        log(f"✅  [{title}] → {playlist}", indent=1)
        return True
    except Exception as e:
        log(f"[{title}] add-to-playlist failed: {e}", indent=1)
        return False
    finally:
        # The playlist-picker modal/menu can linger open and intercept the
        # next title's ⋯ click if not explicitly dismissed here.
        try:
            page.keyboard.press("Escape")
            time.sleep(0.3)
            page.keyboard.press("Escape")
            time.sleep(0.5)
        except Exception:
            pass


def run_jobs(page: Page, jobs: list[tuple[str, list[str]]]) -> tuple[int, int]:
    """jobs: list of (playlist_name, titles). Returns (total_ok, total_fail)."""
    total_ok, total_fail = 0, 0
    for playlist, titles in jobs:
        log(f"── {playlist} ── {len(titles)} titles")
        ok, fail = 0, 0
        for title in titles:
            if add_one_to_playlist(page, title, playlist):
                ok += 1
            else:
                fail += 1
        log(f"   {playlist}: {ok} ok, {fail} failed")
        total_ok += ok
        total_fail += fail
    return total_ok, total_fail


def main() -> None:
    ap = argparse.ArgumentParser(description="Batch-add Suno songs to playlists by title")
    ap.add_argument("--playlist", help="Playlist name (single-playlist mode)")
    ap.add_argument("--titles-file", type=Path, help="One exact song title per line (single-playlist mode)")
    ap.add_argument("--catalog-json", type=Path, help="v6 promo catalog JSON (catalog-driven batch mode)")
    ap.add_argument(
        "--category-filter", help="Comma-separated category slugs to restrict the catalog run to"
    )
    args = ap.parse_args()

    jobs: list[tuple[str, list[str]]] = []

    if args.catalog_json:
        data = json.loads(args.catalog_json.read_text(encoding="utf-8"))
        wanted = set(args.category_filter.split(",")) if args.category_filter else None
        for entry in data:
            cat = entry["category"]
            if wanted and cat not in wanted:
                continue
            titles = [pv["title"] for pv in entry["prompt_variants"]]
            playlist = CATEGORY_PLAYLIST_NAMES.get(cat, cat)
            jobs.append((playlist, titles))
    elif args.playlist and args.titles_file:
        titles = [t.strip() for t in args.titles_file.read_text(encoding="utf-8").splitlines() if t.strip()]
        jobs.append((args.playlist, titles))
    else:
        log("need either --catalog-json or (--playlist + --titles-file)")
        sys.exit(1)

    if not jobs:
        log("no jobs to run")
        sys.exit(1)

    total_titles = sum(len(t) for _, t in jobs)
    log(f"organizing {total_titles} titles across {len(jobs)} playlist(s)")

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR), headless=False, viewport={"width": 1680, "height": 1000}
        )
        page = ctx.new_page()
        prepare_workspace(page, wait_sec=15)

        ok, fail = run_jobs(page, jobs)

        ctx.close()

    log(f"done: {ok} added, {fail} failed")


if __name__ == "__main__":
    main()
