"""HTTP fetch with public-web safety: no captcha/login bypass, fail-soft."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

import httpx

USER_AGENT = "StateVergeSuperAgent/0.2 (+research; respectful; no-bypass)"


@dataclass
class FetchResult:
    url: str
    status_code: int
    ok: bool
    text: str
    latency_ms: float
    error: str = ""
    content_type: str = ""


class SafeFetcher:
    def __init__(self, timeout: float = 25.0, min_interval_s: float = 0.4):
        self.timeout = timeout
        self.min_interval_s = min_interval_s
        self._last_host_ts: dict[str, float] = {}
        self.client = httpx.Client(
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT, "Accept": "*/*"},
        )

    def close(self) -> None:
        self.client.close()

    def _throttle(self, url: str) -> None:
        host = httpx.URL(url).host or ""
        now = time.time()
        last = self._last_host_ts.get(host, 0.0)
        wait = self.min_interval_s - (now - last)
        if wait > 0:
            time.sleep(wait)
        self._last_host_ts[host] = time.time()

    def get(self, url: str) -> FetchResult:
        self._throttle(url)
        t0 = time.time()
        try:
            resp = self.client.get(url)
            latency = (time.time() - t0) * 1000
            text = resp.text if resp.status_code < 500 else ""
            return FetchResult(
                url=str(resp.url),
                status_code=resp.status_code,
                ok=200 <= resp.status_code < 400 and bool(text),
                text=text if 200 <= resp.status_code < 400 else "",
                latency_ms=latency,
                error="" if 200 <= resp.status_code < 400 else f"HTTP_{resp.status_code}",
                content_type=resp.headers.get("content-type", ""),
            )
        except Exception as exc:
            return FetchResult(
                url=url,
                status_code=0,
                ok=False,
                text="",
                latency_ms=(time.time() - t0) * 1000,
                error=f"FETCH_FAILED:{type(exc).__name__}",
            )
