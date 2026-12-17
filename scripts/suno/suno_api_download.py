#!/usr/bin/env python3
"""Download Suno clips by manifest title via studio API (fallback when UI menus fail)."""
from __future__ import annotations

import shutil
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import APIRequestContext, Page

from suno_api_client import SunoApiClient
from suno_dedup import file_md5, scan_md5_index
from suno_title_match import titles_match

AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".aac"}


def _log(msg: str, *, indent: int = 0, log_fn=None) -> None:
    if log_fn:
        log_fn(msg, indent=indent)
    else:
        pad = "  " * indent
        print(f"{pad}{msg}", flush=True)


def _pending_titles(entry: dict, existing: int) -> list[str]:
    titles: list[str] = []
    for variant in entry.get("prompt_variants") or []:
        if isinstance(variant, dict) and variant.get("title"):
            titles.append(str(variant["title"]).strip())
    if existing <= 0:
        return titles
    return titles[existing:] if existing < len(titles) else []


def _download_url(url: str, dest: Path) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urllib.request.urlopen(url, timeout=120) as resp:
            data = resp.read()
        if len(data) < 1000:
            return False
        dest.write_bytes(data)
        return True
    except Exception:
        try:
            dest.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def download_by_manifest(
    page: Page,
    request: APIRequestContext,
    *,
    category: str,
    entry: dict,
    needed: int,
    existing: int,
    library_root: Path,
    log_fn=None,
) -> list[Path]:
    """Match feed clips to pending manifest titles; save as category_NNN.mp3."""
    if needed <= 0:
        return []

    pending = _pending_titles(entry, existing)
    if not pending:
        _log(f"API 下载：无待下载标题（已有 {existing} 首）", indent=1, log_fn=log_fn)
        return []

    cat_dir = library_root / category
    if cat_dir.name != category and library_root.name == category:
        cat_dir = library_root
    cat_dir.mkdir(parents=True, exist_ok=True)

    client = SunoApiClient(page, request)
    client.bootstrap()
    _log("API 拉取歌曲库 …", indent=1, log_fn=log_fn)
    clips = client.fetch_all_clips()
    _log(f"API 共 {len(clips)} 首，待匹配 {len(pending)} 个标题", indent=1, log_fn=log_fn)

    md5_index = scan_md5_index(library_root)
    known_hashes = set(md5_index.keys())
    saved: list[Path] = []
    used_clip_ids: set[str] = set()

    for title in pending:
        if len(saved) >= needed:
            break
        match = None
        for clip in clips:
            cid = str(clip.get("id") or "")
            if not cid or cid in used_clip_ids:
                continue
            if (clip.get("status") or "") not in ("complete", "streaming"):
                continue
            clip_title = str(clip.get("title") or "")
            if not titles_match(title, clip_title):
                continue
            url = str(clip.get("audio_url") or "")
            if not url:
                continue
            match = clip
            break
        if not match:
            _log(f"  未找到: {title[:60]}", indent=2, log_fn=log_fn)
            continue

        cid = str(match["id"])
        url = str(match["audio_url"])
        seq = existing + len(saved) + 1
        dest = cat_dir / f"{category}_{seq:03d}.mp3"
        tmp = cat_dir / f"._{category}_{seq:03d}.part"
        _log(f"  ↓ {dest.name} ← {match.get('title', title)[:50]}", indent=2, log_fn=log_fn)
        if not _download_url(url, tmp):
            _log(f"  ❌ 下载失败: {title[:50]}", indent=2, log_fn=log_fn)
            continue
        try:
            digest = file_md5(tmp)
        except OSError:
            digest = ""
        if digest and digest in known_hashes:
            prior = md5_index.get(digest)
            _log(
                f"  ⏭️  重复 MD5，跳过 ({prior.name if prior else '?'})",
                indent=2,
                log_fn=log_fn,
            )
            tmp.unlink(missing_ok=True)
            continue
        shutil.move(str(tmp), str(dest))
        used_clip_ids.add(cid)
        if digest:
            known_hashes.add(digest)
            md5_index[digest] = dest
        saved.append(dest)
        _log(f"  ✅ {dest.name}", indent=2, log_fn=log_fn)

    return saved
