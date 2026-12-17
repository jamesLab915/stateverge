"""Minimal Suno studio API client using the logged-in Playwright browser session."""
from __future__ import annotations

import base64
import json
import os
import time
from dataclasses import dataclass
from typing import Any

from playwright.sync_api import APIRequestContext, Page

API_BASE = "https://studio-api-prod.suno.com/api"
# Premium plans: override via SUNO_MODEL (e.g. chirp-v4, chirp-auk, chirp-bluejay).
DEFAULT_MODEL = os.environ.get("SUNO_MODEL", "chirp-v4").strip() or "chirp-v4"


def _fresh_browser_token() -> str:
    payload = {"timestamp": int(time.time() * 1000)}
    token = base64.b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode()
    return json.dumps({"token": token})


@dataclass
class StudioClip:
    id: str
    title: str = ""
    status: str = ""
    audio_url: str = ""
    image_url: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StudioClip":
        return cls(
            id=data.get("id") or "",
            title=data.get("title") or "",
            status=data.get("status") or "",
            audio_url=data.get("audio_url") or "",
            image_url=data.get("image_url") or "",
        )


class SunoApiClient:
    def __init__(self, page: Page, request: APIRequestContext):
        self.page = page
        self.request = request
        self.headers: dict[str, str] = {}
        self.user_id: str | None = None

    def bootstrap(self, *, timeout_sec: int = 45) -> None:
        captured: dict[str, str] = {}

        def _capture(req) -> None:
            if "studio-api-prod.suno.com" in req.url:
                captured.update(req.headers)

        self.page.on("request", _capture)
        self.page.goto("https://suno.com/me", wait_until="domcontentloaded", timeout=60_000)
        time.sleep(2)
        for sel in ("text=Songs", "text=Library"):
            try:
                self.page.locator(sel).first.click(timeout=3000)
                time.sleep(1.5)
                break
            except Exception:
                pass

        deadline = time.time() + timeout_sec
        while time.time() < deadline:
            if captured.get("authorization") and captured.get("device-id"):
                break
            time.sleep(0.5)

        # Warm up create page — generate/v2 validates tokens tied to this route.
        if captured.get("authorization"):
            self.page.goto("https://suno.com/create", wait_until="domcontentloaded", timeout=60_000)
            time.sleep(3)
            deadline = time.time() + 20
            while time.time() < deadline:
                if captured.get("browser-token"):
                    break
                time.sleep(0.5)

        self.page.remove_listener("request", _capture)

        if not captured.get("authorization"):
            captured.clear()
            self.page.on("request", _capture)
            self.page.reload(wait_until="domcontentloaded", timeout=60_000)
            time.sleep(3)
            try:
                self.page.locator("text=Songs").first.click(timeout=5000)
                time.sleep(2)
            except Exception:
                pass
            deadline = time.time() + 20
            while time.time() < deadline:
                if captured.get("authorization"):
                    break
                time.sleep(0.5)
            self.page.remove_listener("request", _capture)

        if not captured.get("authorization"):
            raise RuntimeError("无法从 Suno 会话获取 API 认证头，请确认已登录。")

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
        self.headers.setdefault("referer", "https://suno.com/create")
        self.headers.setdefault("origin", "https://suno.com")
        session = self._get_json(f"{API_BASE}/session/")
        self.user_id = ((session.get("user") or {}).get("id")) or None
        if not self.user_id:
            raise RuntimeError("无法读取 Suno user_id。")

    def refresh_auth(self, *, timeout_sec: int = 30) -> None:
        """Re-capture Authorization headers from a live Suno page load."""
        captured: dict[str, str] = {}

        def _capture(req) -> None:
            if "studio-api-prod.suno.com" in req.url and req.headers.get("authorization"):
                captured.update(req.headers)

        self.page.on("request", _capture)
        self.page.goto("https://suno.com/create", wait_until="domcontentloaded", timeout=60_000)
        deadline = time.time() + timeout_sec
        while time.time() < deadline:
            if captured.get("authorization") and captured.get("device-id"):
                break
            time.sleep(0.5)
        self.page.remove_listener("request", _capture)
        if captured.get("authorization"):
            self.headers = dict(captured)

    def _request_headers(self) -> dict[str, str]:
        headers = dict(self.headers)
        headers["browser-token"] = headers.get("browser-token") or _fresh_browser_token()
        headers["content-type"] = "application/json"
        headers.setdefault("referer", "https://suno.com/create")
        headers.setdefault("origin", "https://suno.com")
        return headers

    def _get_json(self, url: str) -> Any:
        resp = self.request.get(url, headers=self._request_headers())
        if resp.status >= 400:
            raise RuntimeError(f"GET {url} -> {resp.status}: {resp.text()[:300]}")
        return resp.json()

    def _post_json(
        self,
        url: str,
        body: dict[str, Any],
        *,
        allow_empty: bool = False,
        retries: int = 5,
    ) -> Any:
        last_err = ""
        for attempt in range(retries):
            resp = self.request.post(url, headers=self._request_headers(), data=json.dumps(body))
            if resp.status == 422 and "token" in resp.text().lower() and attempt + 1 < retries:
                self.refresh_auth()
                time.sleep(2)
                last_err = resp.text()[:300]
                continue
            if resp.status == 429:
                wait = min(30, 2 ** attempt)
                time.sleep(wait)
                last_err = resp.text()[:300]
                continue
            if resp.status >= 400:
                raise RuntimeError(f"POST {url} -> {resp.status}: {resp.text()[:300]}")
            if allow_empty or not resp.text().strip():
                return {}
            return resp.json()
        raise RuntimeError(f"POST {url} rate-limited after retries: {last_err}")

    def fetch_recent_clips(self, *, limit: int = 12) -> list[dict[str, Any]]:
        payload = {
            "cursor": None,
            "limit": limit,
            "filters": {
                "disliked": "False",
                "trashed": "False",
                "fromStudioProject": {"presence": "False"},
                "stem": {"presence": "False"},
                "user": {"presence": "True", "userId": self.user_id},
            },
        }
        data = self._post_json(f"{API_BASE}/feed/v3", payload)
        return data.get("clips") or []

    def fetch_all_clips(self, *, page_size: int = 20) -> list[dict[str, Any]]:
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
            time.sleep(0.35)
        return clips

    def list_playlists(self) -> list[dict[str, Any]]:
        return self.list_all_playlists()

    def list_all_playlists(self, *, include_trashed: bool = False) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        page = 1
        while True:
            trashed = "true" if include_trashed else "false"
            data = self._get_json(
                f"{API_BASE}/playlist/me?page={page}&show_trashed={trashed}&show_sharelist=false"
            )
            batch = data.get("playlists") or []
            if not batch:
                break
            out.extend(batch)
            total = int(data.get("num_total_results") or 0)
            if len(out) >= total:
                break
            page += 1
        return out

    def trash_playlist(self, playlist_id: str) -> None:
        self._post_json(
            f"{API_BASE}/playlist/trash/",
            {"playlist_id": playlist_id},
            allow_empty=True,
        )

    def create_playlist(self, name: str) -> dict[str, Any]:
        return self._post_json(f"{API_BASE}/playlist/create/", {"name": name})

    def get_playlist(self, playlist_id: str) -> dict[str, Any]:
        return self._get_json(f"{API_BASE}/playlist/{playlist_id}/")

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
            allow_empty=True,
        )

    def get_billing(self) -> dict[str, Any]:
        return self._get_json(f"{API_BASE}/billing/info/")

    def generate_v2(
        self,
        *,
        prompt: str,
        is_custom: bool = False,
        tags: str = "",
        title: str = "",
        make_instrumental: bool = True,
        model: str = DEFAULT_MODEL,
    ) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {
            "make_instrumental": make_instrumental,
            "mv": model,
            "prompt": "",
            "generation_type": "TEXT",
        }
        if is_custom:
            payload["tags"] = tags
            payload["title"] = title
            payload["prompt"] = prompt
        else:
            payload["gpt_description_prompt"] = prompt
            if title:
                payload["title"] = title
        data = self._post_json(f"{API_BASE}/generate/v2/", payload)
        return data.get("clips") or []

    def get_clips(self, clip_ids: list[str]) -> list[dict[str, Any]]:
        if not clip_ids:
            return []
        ids = ",".join(clip_ids)
        data = self._get_json(f"{API_BASE}/feed/?ids={ids}")
        return data if isinstance(data, list) else []

    def wait_clips(
        self,
        clip_ids: list[str],
        *,
        timeout_sec: int = 300,
        poll_sec: float = 5.0,
    ) -> list[StudioClip]:
        if not clip_ids:
            return []
        deadline = time.time() + timeout_sec
        last: list[StudioClip] = []
        while time.time() < deadline:
            raw = self.get_clips(clip_ids)
            clips = [StudioClip.from_dict(c) for c in raw]
            last = clips
            if clips and all(c.status in ("streaming", "complete") for c in clips):
                return clips
            if clips and all(c.status == "error" for c in clips):
                return clips
            time.sleep(poll_sec)
        return last
