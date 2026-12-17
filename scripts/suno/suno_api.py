"""Authenticated Suno studio-api helpers (browser session required)."""
from __future__ import annotations

import json
import time
from typing import Any

from playwright.sync_api import APIRequestContext, Page

API_BASE = "https://studio-api-prod.suno.com/api"
ME_URL = "https://suno.com/me"


class SunoApiClient:
    """Reuse Playwright browser auth headers for studio-api-prod.suno.com."""

    def __init__(self, page: Page, request: APIRequestContext):
        self.page = page
        self.request = request
        self.headers: dict[str, str] = {}
        self.user_id: str | None = None

    def bootstrap(self, *, wait_sec: int = 45) -> None:
        captured: dict[str, str] = {}

        def _capture(req) -> None:
            if "feed/v3" in req.url:
                captured.update(req.headers)

        self.page.on("request", _capture)
        self.page.goto(ME_URL, wait_until="domcontentloaded", timeout=60_000)
        deadline = time.time() + wait_sec
        while time.time() < deadline:
            if captured.get("authorization") and captured.get("device-id"):
                break
            time.sleep(0.5)
        if not captured:
            self.page.reload(wait_until="domcontentloaded", timeout=60_000)
            time.sleep(4)
        if not captured:
            raise RuntimeError("无法捕获 Suno API 认证头；请确认已登录 suno.com")

        self.headers = {
            k: v
            for k, v in captured.items()
            if k
            in (
                "authorization",
                "device-id",
                "browser-token",
                "content-type",
                "referer",
                "user-agent",
                "origin",
            )
        }
        self.headers.setdefault("content-type", "application/json")
        self.headers.setdefault("referer", "https://suno.com/")
        self.headers.setdefault("origin", "https://suno.com")

        session = self._get_json(f"{API_BASE}/session/")
        self.user_id = (session.get("user") or {}).get("id")
        if not self.user_id:
            raise RuntimeError("无法读取 Suno user id")

    def _get_json(self, url: str) -> dict[str, Any]:
        resp = self.request.get(url, headers=self.headers)
        if resp.status >= 400:
            raise RuntimeError(f"GET {url} -> {resp.status}: {resp.text()[:300]}")
        return resp.json()

    def _post_json(self, url: str, body: dict[str, Any], *, ok_statuses: set[int] | None = None) -> Any:
        ok = ok_statuses or {200, 201, 204}
        resp = self.request.post(url, headers=self.headers, data=json.dumps(body))
        if resp.status not in ok:
            raise RuntimeError(f"POST {url} -> {resp.status}: {resp.text()[:400]}")
        if resp.status == 204 or not resp.text():
            return None
        return resp.json()

    def fetch_all_clips(self, *, page_size: int = 100) -> list[dict[str, Any]]:
        clips: list[dict[str, Any]] = []
        cursor: str | None = None
        while True:
            payload = {
                "cursor": cursor,
                "limit": page_size,
                "filters": {
                    "disliked": "False",
                    "trashed": "False",
                    "fromStudioProject": {"presence": "False"},
                    "stem": {"presence": "False"},
                    "user": {"presence": "True", "userId": self.user_id},
                },
            }
            data = self._post_json(f"{API_BASE}/feed/v3", payload)
            batch = data.get("clips") or []
            clips.extend(batch)
            if not data.get("has_more"):
                break
            cursor = data.get("next_cursor")
            if not cursor:
                break
        return clips

    def list_playlists(self) -> list[dict[str, Any]]:
        data = self._get_json(f"{API_BASE}/playlist/me?page=1&show_trashed=false&show_sharelist=false")
        return data.get("playlists") or []

    def get_playlist(self, playlist_id: str) -> dict[str, Any]:
        return self._get_json(f"{API_BASE}/playlist/{playlist_id}/")

    def create_playlist(self, name: str) -> dict[str, Any]:
        return self._post_json(f"{API_BASE}/playlist/create/", {"name": name})

    def add_clips(self, playlist_id: str, clip_ids: list[str]) -> None:
        if not clip_ids:
            return
        self._post_json(
            f"{API_BASE}/playlist/update_clips/",
            {
                "playlist_id": playlist_id,
                "update_type": "add",
                "metadata": {"clip_ids": clip_ids},
                "recommendation_metadata": {},
            },
            ok_statuses={204, 200},
        )
