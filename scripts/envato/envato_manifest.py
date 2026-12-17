#!/usr/bin/env python3
"""Build download manifests from curated lists and batch JSON (no web search)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from envato_core import (
    MANIFEST_DIR,
    SLEEP_MUSIC_CATEGORIES,
    extract_item_id,
    is_elements_item_url,
    item_already_acquired,
    log,
    normalize_elements_url,
    utc_now,
)

PICKS_FILE = Path(__file__).parent / "envato_curated_picks.json"
BATCH_FILES: dict[str, Path] = {
    "sleep_batch_01": Path(__file__).parent / "envato_sleep_batch_01.json",
    "sleep_batch_02": Path(__file__).parent / "envato_sleep_batch_02.json",
}


def _item_key(item_id: str, url: str) -> str:
    return item_id.upper() if item_id else url.rstrip("/")


def _add_item(
    bucket: dict[str, dict[str, Any]],
    *,
    url: str,
    title: str,
    category: str,
    root: str,
    item_id: str,
    source: str,
    tier: str = "",
    notes: str = "",
) -> None:
    url = normalize_elements_url(url)
    if not is_elements_item_url(url):
        return
    iid = item_id or extract_item_id(url)
    key = _item_key(iid, url)
    if key in bucket:
        return
    bucket[key] = {
        "item_id": iid,
        "url": url,
        "title": title or iid,
        "category": category,
        "root": root,
        "source": source,
        "tier": tier,
        "notes": notes,
    }


def _from_curated(
    bucket: dict[str, dict[str, Any]],
    *,
    categories: tuple[str, ...] | None = None,
    root: str | None = None,
) -> None:
    data = json.loads(PICKS_FILE.read_text(encoding="utf-8"))
    for pick in data.get("picks", []):
        cat = pick.get("category", "")
        r = pick.get("root", "sfx")
        if categories and cat not in categories:
            continue
        if root and r != root:
            continue
        _add_item(
            bucket,
            url=pick.get("url", ""),
            title=pick.get("title", ""),
            category=cat,
            root=r,
            item_id=pick.get("item_id", ""),
            source="curated",
            tier=pick.get("tier", ""),
            notes=pick.get("why", ""),
        )


def _from_batch(bucket: dict[str, dict[str, Any]], batch_id: str, categories: tuple[str, ...] | None) -> None:
    path = BATCH_FILES.get(batch_id)
    if not path or not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    for track in data.get("tracks", []):
        cat = track.get("category", "")
        if categories and cat not in categories:
            continue
        _add_item(
            bucket,
            url=track.get("url", ""),
            title=track.get("title", ""),
            category=cat,
            root=track.get("root", "sfx"),
            item_id=track.get("item_id", ""),
            source=batch_id,
            notes=track.get("note", ""),
        )


def build_pack(pack_id: str) -> dict[str, Any]:
    bucket: dict[str, dict[str, Any]] = {}

    if pack_id == "sleep_music":
        cats = SLEEP_MUSIC_CATEGORIES
        _from_curated(bucket, categories=cats, root="music")
        _from_batch(bucket, "sleep_batch_01", cats)
        _from_batch(bucket, "sleep_batch_02", cats)
        # music rows only (batch may list sfx — filtered by category)
        items = [i for i in bucket.values() if i.get("root") == "music" and i.get("category") in cats]
    elif pack_id == "sleep_all":
        cats = None
        _from_curated(bucket, categories=None)
        _from_batch(bucket, "sleep_batch_01", None)
        _from_batch(bucket, "sleep_batch_02", None)
        items = list(bucket.values())
    else:
        raise ValueError(f"Unknown pack: {pack_id}")

    items.sort(key=lambda x: (x["category"], x["title"]))
    return {
        "pack": pack_id,
        "built_at": utc_now(),
        "total": len(items),
        "items": items,
    }


def manifest_path(pack_id: str) -> Path:
    return MANIFEST_DIR / f"{pack_id}_queue.json"


def save_manifest(data: dict[str, Any]) -> Path:
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    path = manifest_path(data["pack"])
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def load_manifest(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def pending_items(data: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in data.get("items", []):
        iid = item.get("item_id", "")
        url = item.get("url", "")
        if item_already_acquired(iid, url):
            continue
        out.append(item)
    return out


def merge_manifest_file(pack_id: str, extra_path: Path) -> Path:
    """Merge items from JSON { \"items\": [...] } into pack queue."""
    base_path = manifest_path(pack_id)
    if base_path.exists():
        data = load_manifest(base_path)
    else:
        data = build_pack(pack_id)

    extra = json.loads(extra_path.read_text(encoding="utf-8"))
    by_key: dict[str, dict[str, Any]] = {
        _item_key(i.get("item_id", ""), i.get("url", "")): i for i in data.get("items", [])
    }
    for raw in extra.get("items", []):
        _add_item(
            by_key,
            url=raw.get("url", ""),
            title=raw.get("title", ""),
            category=raw.get("category", "sleep_spa"),
            root=raw.get("root", "music"),
            item_id=raw.get("item_id", ""),
            source=raw.get("source", "manual"),
            notes=raw.get("notes", ""),
        )
    data["items"] = sorted(by_key.values(), key=lambda x: (x["category"], x["title"]))
    data["total"] = len(data["items"])
    data["built_at"] = utc_now()
    path = save_manifest(data)
    pending = pending_items(data)
    log(f"合并 {extra_path.name}: 共 {data['total']} 条 | 待下载 {len(pending)}")
    return path


def build_and_save(pack_id: str) -> Path:
    data = build_pack(pack_id)
    path = save_manifest(data)
    pending = pending_items(data)
    log(f"清单 {pack_id}: 共 {data['total']} 条 | 待下载 {len(pending)} | → {path}")
    return path
