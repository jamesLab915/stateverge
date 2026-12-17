#!/usr/bin/env python3
"""Sync Suno Library playlists — one playlist per holiday variant category.

Matches clips by manifest title from data/holiday_albums/*/*_suno_prompts.json.
Playlist names: ``SV Holiday · Christmas · Gospel Pop``
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from playwright.sync_api import APIRequestContext, Page, sync_playwright

from suno_api_client import SunoApiClient
from suno_workspace import dismiss_restore_dialog

PROFILE_DIR = REPO / "data" / "suno_browser_profile"
HOLIDAY_DATA = REPO / "data" / "holiday_albums"
LOG_DIR = Path(__file__).resolve().parent / "logs"
DEFAULT_PREFIX = "SV Holiday · "
INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")


def log(msg: str, indent: int = 0) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {'  ' * indent}{msg}", flush=True)


def norm_title(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def clear_locks() -> None:
    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        (PROFILE_DIR / name).unlink(missing_ok=True)


def _env_headless() -> bool:
    return __import__("os").environ.get("SUNO_HEADLESS", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


@dataclass
class CategoryProfile:
    category: str
    holiday_key: str
    display_label: str
    titles: list[str] = field(default_factory=list)
    title_norms: set[str] = field(default_factory=set)


def _variant_label(holiday_key: str, category: str) -> str:
    try:
        from agents.holiday_albums.spec import load_config

        cfg = load_config()
        for v in cfg.all_variants(holiday_key):
            if v.slug == category:
                return f"{v.holiday_label} · {v.name}"
    except Exception:
        pass
    parts = category.split("_", 2)
    if len(parts) >= 3:
        holiday = parts[0].replace("_", " ").title()
        name = parts[2].replace("_", " ").title()
        return f"{holiday} · {name}"
    return category.replace("_", " ").title()


def load_holiday_profiles(
    *,
    holidays: list[str] | None = None,
    only_categories: list[str] | None = None,
) -> list[CategoryProfile]:
    wanted_holidays = set(holidays or [])
    wanted_cats = set(only_categories or [])
    profiles: list[CategoryProfile] = []

    for prompts_path in sorted(HOLIDAY_DATA.glob("*/*_suno_prompts.json")):
        holiday_key = prompts_path.parent.name
        if wanted_holidays and holiday_key not in wanted_holidays:
            continue
        raw = json.loads(prompts_path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            continue
        for entry in raw:
            cat = str(entry.get("category") or "").strip()
            if not cat:
                continue
            if wanted_cats and cat not in wanted_cats:
                continue
            titles: list[str] = []
            for variant in entry.get("prompt_variants") or []:
                if isinstance(variant, dict) and variant.get("title"):
                    titles.append(str(variant["title"]).strip())
            if not titles:
                continue
            norms = {norm_title(t) for t in titles if norm_title(t)}
            profiles.append(
                CategoryProfile(
                    category=cat,
                    holiday_key=holiday_key,
                    display_label=_variant_label(holiday_key, cat),
                    titles=titles,
                    title_norms=norms,
                )
            )
    return profiles


def playlist_name(prefix: str, profile: CategoryProfile) -> str:
    return f"{prefix}{profile.display_label}"


def _clip_sort_key(clip: dict) -> tuple:
    status = clip.get("status") or ""
    complete = 0 if status == "complete" else 1
    created = str(clip.get("created_at") or clip.get("createdAt") or "")
    return (complete, created)


def match_clips_for_profile(clips: list[dict], profile: CategoryProfile) -> list[dict]:
    by_norm: dict[str, list[dict]] = {}
    for clip in clips:
        title = clip.get("title") or ""
        n = norm_title(title)
        if not n or n not in profile.title_norms:
            continue
        by_norm.setdefault(n, []).append(clip)

    ordered: list[dict] = []
    seen_ids: set[str] = set()
    for title in profile.titles:
        n = norm_title(title)
        candidates = by_norm.get(n) or []
        if not candidates:
            continue
        best = sorted(candidates, key=_clip_sort_key)[0]
        cid = best.get("id")
        if cid and cid not in seen_ids:
            seen_ids.add(cid)
            ordered.append(best)
    return ordered


def chunked(items: list[str], size: int) -> list[list[str]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def sync_categories(
    categories: list[str] | None = None,
    *,
    page: Page | None = None,
    request: APIRequestContext | None = None,
    prefix: str = DEFAULT_PREFIX,
    dry_run: bool = False,
) -> dict:
    profiles = load_holiday_profiles(only_categories=categories)
    if not profiles:
        return {"synced": [], "message": "no matching holiday categories"}

    owns_browser = page is None
    ctx = None
    if owns_browser:
        clear_locks()
        with sync_playwright() as pw:
            ctx = pw.chromium.launch_persistent_context(
                user_data_dir=str(PROFILE_DIR),
                headless=_env_headless(),
                viewport={"width": 1440, "height": 900},
            )
            page = ctx.new_page()
            dismiss_restore_dialog(page)
            request = ctx.request
            try:
                return _sync_with_client(
                    profiles, page, request, prefix=prefix, dry_run=dry_run
                )
            finally:
                ctx.close()

    assert page is not None and request is not None
    return _sync_with_client(profiles, page, request, prefix=prefix, dry_run=dry_run)


def _sync_with_client(
    profiles: list[CategoryProfile],
    page: Page,
    request: APIRequestContext,
    *,
    prefix: str,
    dry_run: bool,
) -> dict:
    client = SunoApiClient(page, request)
    client.bootstrap()

    log("拉取 Suno 歌曲库 …")
    clips = client.fetch_all_clips()
    log(f"共 {len(clips)} 首，同步 {len(profiles)} 个 holiday 分类播放列表")

    existing = {pl.get("name"): pl for pl in client.list_playlists()}
    report: dict = {"synced": [], "created": 0, "clips_added": 0}

    for profile in profiles:
        matched = match_clips_for_profile(clips, profile)
        name = playlist_name(prefix, profile)
        local_n = 0
        local_dir = INBOX / profile.category
        if local_dir.is_dir():
            local_n = sum(1 for f in local_dir.iterdir() if f.suffix.lower() == ".mp3")

        log(
            f"[{profile.category}] 匹配 {len(matched)}/{len(profile.titles)} 首 "
            f"(本地 mp3 {local_n}) → 「{name}」"
        )
        if dry_run:
            report["synced"].append(
                {
                    "category": profile.category,
                    "playlist": name,
                    "matched": len(matched),
                    "expected": len(profile.titles),
                    "local_mp3": local_n,
                }
            )
            continue

        if not matched:
            continue

        pl = existing.get(name)
        if not pl:
            pl = client.create_playlist(name)
            existing[name] = pl
            report["created"] += 1
            log(f"  创建播放列表「{name}」", indent=1)

        playlist_id = pl["id"]
        already = {
            row.get("clip", {}).get("id")
            for row in (client.get_playlist(playlist_id).get("playlist_clips") or [])
        }
        todo = [c["id"] for c in matched if c.get("id") and c["id"] not in already]
        for batch in chunked(todo, 40):
            if not batch:
                continue
            try:
                client.add_clips(playlist_id, batch)
            except RuntimeError as exc:
                if "length limit" in str(exc).lower() and len(batch) > 1:
                    for single in batch:
                        client.add_clips(playlist_id, [single])
                else:
                    raise
            report["clips_added"] += len(batch)
            time.sleep(0.15)

        total = len(already) + len(todo)
        log(f"  ✅ 新增 {len(todo)} 首，播放列表共 {total} 首", indent=1)
        report["synced"].append(
            {
                "category": profile.category,
                "playlist": name,
                "matched": len(matched),
                "added": len(todo),
                "total_in_playlist": total,
            }
        )

    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync Suno playlists for holiday variants")
    ap.add_argument("--only-category", nargs="*", help="Limit to variant slugs")
    ap.add_argument("--prefix", default=DEFAULT_PREFIX)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--headless", action="store_true")
    args = ap.parse_args()

    import os
    import subprocess

    if subprocess.run(
        ["pgrep", "-f", "suno_batch_auto.py"], capture_output=True
    ).returncode == 0:
        log("skip — suno_batch_auto active (shared browser profile)")
        return 0

    if args.headless:
        os.environ["SUNO_HEADLESS"] = "1"

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = LOG_DIR / f"holiday_playlist_sync_{stamp}.json"

    report = sync_categories(args.only_category, prefix=args.prefix, dry_run=args.dry_run)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"报告: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
