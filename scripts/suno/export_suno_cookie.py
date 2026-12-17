#!/usr/bin/env python3
"""Export SUNO_COOKIE string from logged-in Playwright profile."""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PROFILE = REPO / "data/suno_browser_profile"
OUT = REPO / "data/holiday_albums/.suno_cookie"


def export_cookie() -> str:
    sys.path.insert(0, str(REPO / "scripts/suno"))
    from playwright.sync_api import sync_playwright

    if not PROFILE.is_dir():
        raise RuntimeError(f"Profile missing: {PROFILE}")

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE),
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = ctx.new_page()
        page.goto("https://suno.com/create", wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_timeout(3000)
        # Must include auth.suno.com __client or Clerk returns sessions=[]
        cookies = ctx.cookies()
        ctx.close()

    if not cookies:
        raise RuntimeError("No cookies found — login in browser first (scripts/suno/suno_reauth.py)")

    # Clerk needs auth.suno.com __client + suno.com __session (all ASCII name=value)
    parts = []
    for c in cookies:
        name = c.get("name") or ""
        value = c.get("value") or ""
        if not name or not value:
            continue
        try:
            name.encode("ascii")
            value.encode("ascii")
        except UnicodeEncodeError:
            continue
        parts.append(f"{name}={value}")

    if not parts:
        raise RuntimeError("No usable ASCII cookies exported")

    cookie_str = "; ".join(parts)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(cookie_str, encoding="ascii")
    OUT.chmod(0o600)
    return cookie_str


def main() -> int:
    try:
        s = export_cookie()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(f"OK: {len(s)} chars, {s.count(';')+1} cookies")
    print(f"saved: {OUT}")
    print("Use: export SUNO_COOKIE=\"$(cat data/holiday_albums/.suno_cookie)\"")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
