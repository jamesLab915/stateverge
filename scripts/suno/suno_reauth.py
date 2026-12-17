#!/usr/bin/env python3
"""Clear Suno session and open a visible browser for manual re-login."""
from __future__ import annotations

import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
PROFILE = REPO / "data/suno_browser_profile"
SUNO_CREATE = "https://suno.com/create"


def _clear_locks(profile: Path) -> None:
    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        p = profile / name
        try:
            if p.exists() or p.is_symlink():
                p.unlink(missing_ok=True)
        except OSError:
            pass


def _logged_in(page) -> bool:
    for sel in ("text=Sign in", "text=Log in", "text=Sign In", "a[href*='sign-in']"):
        try:
            if page.locator(sel).first.is_visible(timeout=800):
                return False
        except Exception:
            pass
    try:
        return page.locator("textarea").first.is_visible(timeout=2000)
    except Exception:
        return False


def clear_profile(*, backup: bool = True) -> Path | None:
    if not PROFILE.exists():
        PROFILE.mkdir(parents=True, exist_ok=True)
        print("profile: (was empty, created fresh dir)")
        return None
    backup_path = None
    if backup:
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_path = REPO / "data" / f"suno_browser_profile_backup_{ts}"
        shutil.move(str(PROFILE), str(backup_path))
        print(f"backup: {backup_path}")
    else:
        shutil.rmtree(PROFILE, ignore_errors=True)
        print("profile: deleted (no backup)")
    PROFILE.mkdir(parents=True, exist_ok=True)
    return backup_path


def wait_for_login(page, *, timeout_sec: int = 900) -> bool:
    print("\n请在弹出的 Chromium 窗口登录 Suno（Google / Apple / 邮箱均可）。")
    print("登录成功后应能看到 Create 页和 Song Description 输入框。")
    print(f"等待最多 {timeout_sec // 60} 分钟…\n")
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        try:
            if _logged_in(page):
                return True
        except Exception:
            pass
        time.sleep(4)
    return False


def main() -> int:
    import os

    do_clear = "--no-clear" not in sys.argv
    if do_clear:
        clear_profile(backup=True)
    else:
        _clear_locks(PROFILE)

    headless = os.environ.get("SUNO_HEADLESS", "").strip().lower() in ("1", "true", "yes")
    with sync_playwright() as p:
        _clear_locks(PROFILE)
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE),
            headless=headless,
            viewport={"width": 1440, "height": 900},
            args=["--disable-blink-features=AutomationControlled", "--no-first-run"],
        )
        page = ctx.new_page()
        page.goto(SUNO_CREATE, wait_until="domcontentloaded", timeout=60_000)
        time.sleep(3)

        if _logged_in(page):
            print("already logged in on fresh/existing profile")
        elif not wait_for_login(page):
            shot = REPO / "scripts/suno/reauth_timeout.png"
            page.screenshot(path=str(shot))
            print(f"timeout — screenshot: {shot}")
            ctx.close()
            return 1

        page.goto(SUNO_CREATE, wait_until="domcontentloaded", timeout=30_000)
        time.sleep(2)
        hint = page.locator("body").inner_text()[:300]
        shot = REPO / "scripts/suno/reauth_ok.png"
        page.screenshot(path=str(shot))
        print("login OK — session saved in data/suno_browser_profile")
        print(f"screenshot: {shot}")
        ctx.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
