#!/usr/bin/env python3
"""Probe Suno library / playlist DOM (logged-in profile required)."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import sync_playwright

from suno_workspace import dismiss_restore_dialog

PROFILE = Path.home() / "StateVerge" / "data" / "suno_browser_profile"


def probe(page, url: str, label: str) -> dict:
    page.goto(url, wait_until="domcontentloaded", timeout=60_000)
    time.sleep(4)
    dismiss_restore_dialog(page)
    data = page.evaluate(
        """() => {
        const texts = new Set();
        document.querySelectorAll('button, a, [role="button"]').forEach(el => {
            const t = (el.textContent || '').trim();
            if (t && t.length < 80) texts.add(t);
        });
        const labels = [...document.querySelectorAll('[aria-label]')]
            .map(el => el.getAttribute('aria-label'))
            .filter(l => l && /playlist|library|workspace|song|clip|add|new|create|select/i.test(l));
        const testids = [...document.querySelectorAll('[data-testid]')]
            .map(el => el.getAttribute('data-testid'))
            .filter(t => /playlist|library|clip|song|workspace/i.test(t));
        const links = [...document.querySelectorAll('a[href]')]
            .map(a => a.getAttribute('href'))
            .filter(h => h && /playlist|library|workspace/i.test(h));
        const inputs = [...document.querySelectorAll('input, textarea')]
            .map(el => ({
                ph: el.placeholder || '',
                type: el.type || el.tagName,
                testid: el.getAttribute('data-testid') || '',
            }))
            .filter(x => x.ph || x.testid);
        return {
            url: location.href,
            title: document.title,
            playlist_text_hits: [...texts].filter(t => /playlist|播放列表|workspace|library|new/i.test(t)).slice(0, 40),
            aria_labels: [...new Set(labels)].sort(),
            testids: [...new Set(testids)].sort(),
            links: [...new Set(links)].slice(0, 30),
            inputs: inputs.slice(0, 15),
            song_links: document.querySelectorAll('a[href*="/song/"]').length,
            clip_rows: document.querySelectorAll('[data-testid="clip-row"]').length,
        };
    }"""
    )
    print(f"\n=== {label} ===")
    print(json.dumps(data, indent=2, ensure_ascii=False))
    return data


def main() -> None:
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE),
            headless=False,
            viewport={"width": 1680, "height": 1000},
        )
        page = ctx.new_page()
        probe(page, "https://suno.com/library", "library")
        probe(page, "https://suno.com/create", "create+workspace")
        shot = Path(__file__).parent / "debug_probe_playlists.png"
        page.screenshot(path=str(shot), full_page=True)
        print(f"\nscreenshot: {shot}")
        input("Enter to close… ")
        ctx.close()


if __name__ == "__main__":
    main()
