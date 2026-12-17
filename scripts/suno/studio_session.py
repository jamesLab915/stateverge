"""Playwright-backed session for studio-api-prod.suno.com."""
from __future__ import annotations

import os
import time
from pathlib import Path

from playwright.sync_api import BrowserContext, Playwright, sync_playwright

from suno_api_client import SunoApiClient

REPO = Path(__file__).resolve().parents[2]
PROFILE_DIR = REPO / "data/suno_browser_profile"


def _env_flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


def _clear_profile_locks() -> None:
    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        path = PROFILE_DIR / name
        if path.exists() or path.is_symlink():
            path.unlink(missing_ok=True)


class StudioSession:
    """One logged-in browser context + authenticated studio API client."""

    def __init__(self, *, headless: bool | None = None):
        self.headless = _env_flag("SUNO_HEADLESS") if headless is None else headless
        self._pw: Playwright | None = None
        self._ctx: BrowserContext | None = None
        self.client: SunoApiClient | None = None
        self.page = None

    def __enter__(self) -> "StudioSession":
        _clear_profile_locks()
        self._pw = sync_playwright().start()
        self._ctx = self._pw.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=self.headless,
            args=["--disable-blink-features=AutomationControlled"],
        )
        self.page = self._ctx.new_page()
        self.client = SunoApiClient(self.page, self._ctx.request)
        self.client.bootstrap(timeout_sec=60)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._ctx:
            try:
                self._ctx.close()
            except Exception:
                pass
        if self._pw:
            try:
                self._pw.stop()
            except Exception:
                pass
        time.sleep(1)
