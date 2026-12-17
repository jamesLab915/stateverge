"""Verify presence of specific videos on the Rumble content dashboard by search."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.config_loader import load_config
from agents.rumble_uploader import _browser_context

CONTENT_URL = "https://rumble.com/account/content"
CHECKS = {
    "City Lights": "v7bi0ce",
    "Manhattan Daily Driving Light Rain": "v7bjkqy",
}


def main() -> int:
    cfg = load_config()
    with _browser_context(cfg, headless=True) as ctx:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        for name, vid in CHECKS.items():
            page.goto(CONTENT_URL, wait_until="domcontentloaded", timeout=60_000)
            page.wait_for_timeout(2500)
            s = None
            for sel in ("input[type=search]", "input[placeholder*='earch']", ".search input"):
                s = page.query_selector(sel)
                if s:
                    break
            if s:
                try:
                    s.click(); s.fill(name); page.keyboard.press("Enter"); page.wait_for_timeout(3500)
                except Exception:
                    pass
            present = page.evaluate(
                "(vid) => !!document.querySelector('a[href*=\"'+vid+'\"]')", vid
            )
            print(f"{name} ({vid}) present = {present}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
