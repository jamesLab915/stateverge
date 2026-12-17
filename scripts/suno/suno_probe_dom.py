#!/usr/bin/env python3
"""Dump Suno workspace DOM selectors (run with logged-in profile)."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import sync_playwright

from suno_workspace import dismiss_restore_dialog, ensure_list_view

PROFILE = Path.home() / "StateVerge" / "data" / "suno_browser_profile"


def main() -> None:
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE),
            headless=False,
            viewport={"width": 1680, "height": 1000},
        )
        page = ctx.new_page()
        page.goto("https://suno.com/create", wait_until="domcontentloaded", timeout=60_000)
        time.sleep(4)
        dismiss_restore_dialog(page)
        for sel in ("button:has-text('My Workspace')", "text=My Workspace"):
            try:
                page.locator(sel).first.click(timeout=3000)
                time.sleep(2)
                break
            except Exception:
                pass

        before = page.evaluate(
            """() => {
            const dump = (root) => {
                const testids = new Set();
                (root || document).querySelectorAll('[data-testid]').forEach(el => {
                    testids.add(el.getAttribute('data-testid'));
                });
                const labels = [];
                (root || document).querySelectorAll('button[aria-label]').forEach(b => {
                    const l = b.getAttribute('aria-label');
                    if (l && (l.includes('List') || l.includes('Grid') || l.includes('More') || l.includes('clip')))
                        labels.push(l);
                });
                return {
                    clip_row: document.querySelectorAll('[data-testid="clip-row"]').length,
                    testids: [...testids].filter(t => /clip|song|workspace|browser/i.test(t)).sort(),
                    view_labels: labels,
                    song_links: document.querySelectorAll('a[href*="/song/"]').length,
                };
            };
            const root = document.querySelector('.clip-browser-list-scroller')
                || document.querySelector('[class*="clip-browser"]');
            return { grid: dump(document), scroller: root ? dump(root) : null };
        }"""
        )
        print("=== GRID view ===")
        print(json.dumps(before, indent=2, ensure_ascii=False))

        ensure_list_view(page)
        time.sleep(2)
        after = page.evaluate(
            """() => ({
            clip_row: document.querySelectorAll('[data-testid="clip-row"]').length,
            song_links: document.querySelectorAll('a[href*="/song/"]').length,
            list_buttons: [...document.querySelectorAll('button')].map(b => b.getAttribute('aria-label')).filter(l => l && /list|grid/i.test(l)),
        })"""
        )
        print("\n=== after ensure_list_view ===")
        print(json.dumps(after, indent=2, ensure_ascii=False))

        shot = Path(__file__).parent / "debug_probe_dom.png"
        page.screenshot(path=str(shot), full_page=True)
        print(f"\nscreenshot: {shot}")
        input("Enter to close… ")
        ctx.close()


if __name__ == "__main__":
    main()
