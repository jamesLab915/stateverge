#!/usr/bin/env python3
"""Headless probe: is the persistent Suno profile still logged in?"""
from __future__ import annotations

import time
from pathlib import Path

from playwright.sync_api import sync_playwright

PROFILE_DIR = Path.home() / "StateVerge" / "data" / "suno_browser_profile"
SUNO_CREATE = "https://suno.com/create"


def _clear_locks():
    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        p = PROFILE_DIR / name
        try:
            if p.exists() or p.is_symlink():
                p.unlink(missing_ok=True)
        except OSError:
            pass


def main() -> int:
    _clear_locks()
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=True,
            viewport={"width": 1440, "height": 900},
            args=["--disable-blink-features=AutomationControlled", "--no-first-run"],
        )
        page = ctx.new_page()
        try:
            page.goto(SUNO_CREATE, wait_until="domcontentloaded", timeout=45_000)
            time.sleep(4)
            url = page.url
            logged_out = False
            for sel in ("text=Sign in", "text=Log in", "text=Sign In", "a[href*='sign-in']"):
                try:
                    if page.locator(sel).first.is_visible(timeout=1500):
                        logged_out = True
                        break
                except Exception:
                    pass
            # also look for a create affordance as positive signal
            has_textarea = False
            try:
                has_textarea = page.locator("textarea").first.is_visible(timeout=3000)
            except Exception:
                pass
            print(f"URL={url}")
            print(f"LOGGED_IN={'false' if logged_out else 'true'}")
            print(f"HAS_TEXTAREA={'true' if has_textarea else 'false'}")
        finally:
            ctx.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
