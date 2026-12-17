#!/usr/bin/env python3
"""Open a visible browser on suno.com with a dedicated profile so the owner can sign in by hand.

The login is saved in the profile directory; suno_batch_auto.py then uses it via
``SUNO_PROFILE_DIR=<dir>``. Credentials are never typed or read by this script.

    python3 scripts/suno/suno_login.py [PROFILE_DIR] [--wait-min 15]
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
DEFAULT_PROFILE = REPO / "data" / "suno_browser_profile_new"


def signed_in(page) -> bool:
    try:
        text = page.inner_text("body", timeout=3000)
    except Exception:
        return False
    low = text.lower()
    return "library" in low and "studio" in low and not any(k in low for k in ("sign in", "log in", "sign up"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("profile", nargs="?", type=Path, default=DEFAULT_PROFILE)
    ap.add_argument("--wait-min", type=float, default=15)
    a = ap.parse_args()
    a.profile.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            str(a.profile), headless=False, viewport={"width": 1280, "height": 860},
            args=["--no-first-run", "--disable-blink-features=AutomationControlled"],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://suno.com/create", timeout=60000)
        print(f"Browser open on suno.com (profile {a.profile}). Sign in there; waiting up to {a.wait_min:g} min...", flush=True)
        deadline = time.time() + a.wait_min * 60
        ok = False
        while time.time() < deadline:
            if signed_in(page):
                time.sleep(5)  # let the session cookies flush to disk
                if signed_in(page):
                    ok = True
                    break
            time.sleep(3)
        print("SIGNED_IN" if ok else "TIMEOUT: not signed in", flush=True)
        ctx.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
