"""PiAPI Suno task client (https://api.piapi.ai/api/v1/task)."""
from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import Any

from pathlib import Path

import requests

API_BASE = os.getenv("PIAPI_BASE_URL", "https://api.piapi.ai").rstrip("/")
DEFAULT_MV = os.getenv("PIAPI_SUNO_MV", "chirp-crow")
REPO = Path(__file__).resolve().parents[2]
KEY_FILE = REPO / "data/holiday_albums/.piapi_key"


def _load_api_key() -> str:
    for name in ("PIAPI_API_KEY", "PIAPI_KEY", "GOAPI_API_KEY", "X_API_KEY"):
        val = os.getenv(name, "").strip()
        if val:
            return val
    if KEY_FILE.is_file():
        return KEY_FILE.read_text(encoding="utf-8").strip()
    return ""


@dataclass
class PiAPIClip:
    id: str
    title: str = ""
    status: str = ""
    audio_url: str = ""
    image_url: str = ""

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PiAPIClip":
        return cls(
            id=str(data.get("id") or ""),
            title=str(data.get("title") or ""),
            status=str(data.get("status") or "complete"),
            audio_url=str(data.get("audio_url") or ""),
            image_url=str(data.get("image_url") or ""),
        )


class PiAPIClient:
    def __init__(self, api_key: str | None = None):
        key = (api_key or _load_api_key()).strip()
        if not key:
            raise RuntimeError(
                "PIAPI_API_KEY not set.\n"
                "  Add to ~/StateVerge/.env:  PIAPI_API_KEY=...\n"
                "  Or save key to: data/holiday_albums/.piapi_key"
            )
        self.api_key = key
        self.session = requests.Session()
        self.session.headers.update({"X-API-Key": key, "Content-Type": "application/json"})

    def _url(self, path: str) -> str:
        return f"{API_BASE}{path}"

    def create_music_task(
        self,
        *,
        prompt: str,
        title: str = "",
        tags: str = "",
        is_custom: bool = False,
        make_instrumental: bool = True,
        mv: str = DEFAULT_MV,
    ) -> str:
        inp: dict[str, Any] = {"mv": mv, "make_instrumental": make_instrumental}
        if is_custom:
            inp["prompt"] = prompt
            if title:
                inp["title"] = title
            if tags:
                inp["tags"] = tags
        else:
            inp["gpt_description_prompt"] = prompt
            if title:
                inp["title"] = title

        body = {"model": "suno", "task_type": "music", "input": inp}
        resp = self.session.post(self._url("/api/v1/task"), json=body, timeout=60)
        if resp.status_code >= 400:
            raise RuntimeError(f"PiAPI create task HTTP {resp.status_code}: {resp.text[:400]}")
        data = resp.json()
        if data.get("code") not in (200, 0, None) and not data.get("data"):
            raise RuntimeError(f"PiAPI create failed: {data.get('message') or data}")
        task_id = (data.get("data") or {}).get("task_id")
        if not task_id:
            raise RuntimeError(f"PiAPI create: no task_id in {data}")
        return str(task_id)

    def get_task(self, task_id: str) -> dict[str, Any]:
        resp = self.session.get(self._url(f"/api/v1/task/{task_id}"), timeout=60)
        if resp.status_code >= 400:
            raise RuntimeError(f"PiAPI get task HTTP {resp.status_code}: {resp.text[:400]}")
        return resp.json()

    @staticmethod
    def _task_status(payload: dict[str, Any]) -> str:
        data = payload.get("data") or {}
        return str(data.get("status") or "").lower().strip()

    @staticmethod
    def _extract_clips(payload: dict[str, Any]) -> list[PiAPIClip]:
        data = payload.get("data") or {}
        out = data.get("output")
        clips: list[PiAPIClip] = []
        if isinstance(out, list):
            for item in out:
                if isinstance(item, dict) and item.get("audio_url"):
                    clips.append(PiAPIClip.from_dict(item))
        elif isinstance(out, dict):
            songs = out.get("songs") or out.get("clips") or []
            if isinstance(songs, list):
                for item in songs:
                    if isinstance(item, dict) and item.get("audio_url"):
                        clips.append(PiAPIClip.from_dict(item))
        task_result = data.get("task_result") or {}
        task_output = task_result.get("task_output") if isinstance(task_result, dict) else None
        if isinstance(task_output, dict):
            songs = task_output.get("songs") or task_output.get("clips") or []
            if isinstance(songs, list):
                for item in songs:
                    if isinstance(item, dict) and item.get("audio_url"):
                        clips.append(PiAPIClip.from_dict(item))
        return clips

    def wait_task(
        self,
        task_id: str,
        *,
        timeout_sec: int = 300,
        poll_sec: float = 5.0,
    ) -> list[PiAPIClip]:
        deadline = time.time() + timeout_sec
        last_status = ""
        while time.time() < deadline:
            payload = self.get_task(task_id)
            status = self._task_status(payload)
            last_status = status
            if status in ("completed", "success", "complete"):
                clips = self._extract_clips(payload)
                if clips:
                    return clips
                raise RuntimeError(f"PiAPI task {task_id} completed but no audio_url in output")
            if status in ("failed", "error"):
                err = (payload.get("data") or {}).get("error") or payload.get("message")
                raise RuntimeError(f"PiAPI task failed: {err or payload}")
            time.sleep(poll_sec)
        raise RuntimeError(f"PiAPI task {task_id} timeout (last status={last_status})")

    def generate(
        self,
        *,
        prompt: str,
        title: str = "",
        tags: str = "",
        is_custom: bool = False,
        make_instrumental: bool = True,
        mv: str = DEFAULT_MV,
        timeout_sec: int = 300,
    ) -> list[PiAPIClip]:
        task_id = self.create_music_task(
            prompt=prompt,
            title=title,
            tags=tags,
            is_custom=is_custom,
            make_instrumental=make_instrumental,
            mv=mv,
        )
        return self.wait_task(task_id, timeout_sec=timeout_sec)

    def account_info(self) -> dict[str, Any]:
        """Best-effort balance/credits probe."""
        for path in ("/account/info", "/api/v1/account"):
            try:
                resp = self.session.get(self._url(path), timeout=30)
                if resp.ok:
                    return resp.json()
            except Exception:
                pass
        return {"note": "Set PIAPI_API_KEY; Suno on PiAPI may be discontinued — see piapi.ai/docs/sunsetting-suno"}
