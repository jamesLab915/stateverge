"""YouTube Policy Intelligence — official sources only; no myth ingestion."""

from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Official public documentation anchors (not blog advice)
OFFICIAL_SOURCES: list[dict[str, str]] = [
    {
        "category": "Community Guidelines",
        "url": "https://www.youtube.com/howyoutubeworks/policies/community-guidelines/",
    },
    {
        "category": "Spam / deceptive practices",
        "url": "https://support.google.com/youtube/answer/2801973",
    },
    {
        "category": "Copyright",
        "url": "https://www.youtube.com/howyoutubeworks/policies/copyright/",
    },
    {
        "category": "Music / Content ID",
        "url": "https://support.google.com/youtube/answer/2797370",
    },
    {
        "category": "AI / synthetic content",
        "url": "https://support.google.com/youtube/answer/14328491",
    },
    {
        "category": "Monetization / reused content",
        "url": "https://support.google.com/youtube/answer/1311392",
    },
    {
        "category": "YouTube Data API",
        "url": "https://developers.google.com/youtube/v3/docs",
    },
    {
        "category": "Thumbnail / metadata practices",
        "url": "https://support.google.com/youtube/answer/12340300",
    },
]


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def refresh_policy_kb(root: Path, *, fetch: bool = False, timeout: float = 20.0) -> dict[str, Any]:
    """Update youtube_policy catalog. fetch=True downloads official pages (optional)."""
    kb = root / "docs" / "autonomous" / "youtube_policy"
    kb.mkdir(parents=True, exist_ok=True)
    catalog_path = kb / "catalog.json"
    prev: dict[str, Any] = {}
    if catalog_path.is_file():
        try:
            prev = json.loads(catalog_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            prev = {}

    entries = []
    changes = []
    for src in OFFICIAL_SOURCES:
        entry: dict[str, Any] = {
            "category": src["category"],
            "source_url": src["url"],
            "retrieved_at": None,
            "document_hash": None,
            "fetch_status": "listed_only",
            "summary": "Official source registered; content not paraphrased into strategy.",
            "trust": "OFFICIAL",
        }
        if fetch:
            try:
                req = urllib.request.Request(
                    src["url"],
                    headers={"User-Agent": "StateVergePolicyBot/1.0 (compliance; +local)"},
                )
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    body = resp.read(500_000)
                h = hashlib.sha256(body).hexdigest()
                entry["retrieved_at"] = _utc()
                entry["document_hash"] = h
                entry["fetch_status"] = "fetched"
                old_h = None
                for pe in prev.get("entries") or []:
                    if pe.get("source_url") == src["url"]:
                        old_h = pe.get("document_hash")
                if old_h and old_h != h:
                    changes.append({"url": src["url"], "category": src["category"], "change": "hash_diff"})
                    entry["change_detected"] = True
            except Exception as exc:
                entry["fetch_status"] = "fetch_failed"
                entry["error"] = repr(exc)
        entries.append(entry)

    catalog = {
        "version": "youtube_policy_kb_v1",
        "updated_at": _utc(),
        "note": "POLICY ≠ algorithm myths. Internet claims must stay unverified_observation.",
        "entries": entries,
        "changes": changes,
    }
    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return catalog
