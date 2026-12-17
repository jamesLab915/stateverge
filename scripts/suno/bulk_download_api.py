#!/usr/bin/env python3
"""
Bulk-download ALL songs from Suno library via direct HTTP API (no Playwright requests).
1. Opens Chrome briefly to capture auth headers from live session
2. Uses requests library to paginate through all clips
3. Downloads audio files and organizes into holiday/variant folders
4. Deduplicates by MD5

Usage:
  .venv_suno/bin/python3 scripts/suno/bulk_download_api.py [--list] [--limit N]
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import requests
from playwright.sync_api import sync_playwright

PROFILE_DIR = Path.home() / "StateVerge" / "data" / "suno_browser_profile"
INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
API_BASE = "https://studio-api-prod.suno.com/api"

SLUG_TO_FOLDER: dict[str, tuple[str, str]] = {
    "christmas_a_orchestral":                  ("christmas", "orchestral"),
    "christmas_b_gospel_pop":                  ("christmas", "gospel_pop"),
    "christmas_c_solo_piano_ambient":           ("christmas", "solo_piano_ambient"),
    "thanksgiving_a_americana_folk":           ("thanksgiving", "americana_folk"),
    "thanksgiving_b_soul_gospel":              ("thanksgiving", "soul_gospel"),
    "thanksgiving_c_meditative_piano":         ("thanksgiving", "meditative_piano"),
    "new_year_a_epic_cinematic":               ("new_year", "epic_cinematic"),
    "new_year_b_reflective_acoustic":          ("new_year", "reflective_acoustic"),
    "new_year_c_electronic_atmospheric":       ("new_year", "electronic_atmospheric"),
    "valentines_a_late_night_jazz":            ("valentines", "late_night_jazz"),
    "valentines_b_contemporary_pop_ballad":    ("valentines", "contemporary_pop_ballad"),
    "valentines_c_rb_soul":                    ("valentines", "rb_soul"),
    "easter_a_sacred_choral":                  ("easter", "sacred_choral"),
    "easter_b_indie_folk_spring":              ("easter", "indie_folk_spring"),
    "halloween_a_cinematic_horror_orchestral": ("halloween", "cinematic_horror_orchestral"),
    "summer_a_tropical_pop":                   ("summer", "tropical_pop"),
    "summer_b_chillwave_lo_fi":                ("summer", "chillwave_lo_fi"),
    "summer_c_worship_outdoor":                ("summer", "worship_outdoor"),
    "autumn_a_cinematic_piano_strings":        ("autumn", "cinematic_piano_strings"),
    "independence_day_a_patriotic_orchestral": ("independence_day", "patriotic_orchestral"),
    "winter_a_orchestral_snowscape":           ("winter", "orchestral_snowscape"),
}

# Match against the 'gpt_description_prompt' field (= our submitted style string)
# Each variant has a unique opening phrase — longest match wins.
STYLE_KEYWORDS: list[tuple[str, str]] = [
    # Christmas (unique style — doesn't follow ambient-companion pattern)
    ("cinematic orchestral christmas",          "christmas_a_orchestral"),
    ("contemporary gospel christmas",           "christmas_b_gospel_pop"),
    ("peaceful winter ambient companion",       "christmas_c_solo_piano_ambient"),
    # Easter
    ("spring renewal ambient companion, calm",  "easter_a_sacred_choral"),
    ("spring renewal ambient companion, cozy",  "easter_b_indie_folk_spring"),
    # Halloween
    ("dark atmospheric ambient companion",      "halloween_a_cinematic_horror_orchestral"),
    # Independence Day
    ("reflective patriotic ambient companion",  "independence_day_a_patriotic_orchestral"),
    # New Year
    ("hopeful midnight ambient companion, calm",     "new_year_a_epic_cinematic"),
    ("hopeful midnight ambient companion, cozy",     "new_year_b_reflective_acoustic"),
    ("hopeful midnight ambient companion, deep rest","new_year_c_electronic_atmospheric"),
    ("hopeful midnight ambient companion",           "new_year_a_epic_cinematic"),  # fallback
    # Summer
    ("sunlit calm ambient companion, calm",     "summer_a_tropical_pop"),
    ("sunlit calm ambient companion, cozy",     "summer_b_chillwave_lo_fi"),
    ("sunlit calm ambient companion, deep rest","summer_c_worship_outdoor"),
    ("sunlit calm ambient companion",           "summer_a_tropical_pop"),
    # Thanksgiving
    ("grateful autumn ambient companion, calm",     "thanksgiving_a_americana_folk"),
    ("grateful autumn ambient companion, cozy",     "thanksgiving_b_soul_gospel"),
    ("grateful autumn ambient companion, deep rest","thanksgiving_c_meditative_piano"),
    ("grateful autumn ambient companion",           "thanksgiving_a_americana_folk"),
    # Valentines
    ("warm intimate ambient companion, calm",     "valentines_a_late_night_jazz"),
    ("warm intimate ambient companion, cozy",     "valentines_b_contemporary_pop_ballad"),
    ("warm intimate ambient companion, deep rest","valentines_c_rb_soul"),
    ("warm intimate ambient companion",           "valentines_a_late_night_jazz"),
    # Autumn
    ("melancholic fall ambient companion, calm",  "autumn_a_cinematic_piano_strings"),
    ("melancholic fall ambient companion",        "autumn_a_cinematic_piano_strings"),
    # Winter
    ("crystalline sleep ambient companion, calm", "winter_a_orchestral_snowscape"),
    ("crystalline sleep ambient companion",       "winter_a_orchestral_snowscape"),
]

# Legacy tag-based fallback keywords
CATEGORY_KEYWORDS: list[tuple[str, str]] = [
    ("gospel pop",       "christmas_b_gospel_pop"),
    ("solo piano",       "christmas_c_solo_piano_ambient"),
    ("orchestral",       "christmas_a_orchestral"),
]


def log(msg: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def fresh_browser_token() -> str:
    payload = json.dumps({"timestamp": int(time.time() * 1000)}).encode()
    return json.dumps({"token": base64.b64encode(payload).decode()})


def infer_slug(clip: dict) -> str | None:
    meta = clip.get("metadata") or {}
    # Primary: match against gpt_description_prompt (our submitted style string)
    gdp = (meta.get("gpt_description_prompt") or "").lower()
    for kw, slug in STYLE_KEYWORDS:
        if kw in gdp:
            return slug
    # Fallback: match against tags + title
    tags = (meta.get("tags") or clip.get("tags") or "").lower()
    title = (clip.get("title") or "").lower()
    haystack = tags + " " + title
    for kw, slug in CATEGORY_KEYWORDS:
        if kw in haystack:
            return slug
    return None


def sanitize(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip()[:80]


def file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def capture_auth_headers() -> dict[str, str]:
    """Open Suno in Chrome, intercept /feed/v3 request headers."""
    captured: dict[str, str] = {}
    user_id_holder: list[str] = []

    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        (PROFILE_DIR / name).unlink(missing_ok=True)

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=False,
            viewport={"width": 1280, "height": 900},
            args=["--disable-blink-features=AutomationControlled", "--no-first-run"],
        )
        page = ctx.new_page()

        def _on_request(req):
            if "feed/v3" in req.url and req.headers.get("authorization"):
                captured.update(req.headers)

        page.on("request", _on_request)
        page.goto("https://suno.com/me", wait_until="domcontentloaded", timeout=60_000)
        time.sleep(2)
        for sel in ("text=Songs", "text=Library", "[href*='/me']"):
            try:
                page.locator(sel).first.click(timeout=3000)
                time.sleep(1.5)
                break
            except Exception:
                pass

        deadline = time.time() + 45
        while time.time() < deadline:
            if captured.get("authorization"):
                break
            time.sleep(0.5)

        if not captured.get("authorization"):
            page.goto("https://suno.com/create", wait_until="domcontentloaded", timeout=30_000)
            time.sleep(3)
            deadline = time.time() + 20
            while time.time() < deadline:
                if captured.get("authorization"):
                    break
                time.sleep(0.5)

        ctx.close()

    if not captured.get("authorization"):
        raise RuntimeError("无法获取 Suno 认证头，请确认已登录。")

    log(f"Auth captured. device-id={captured.get('device-id', '?')[:8]}…")
    return dict(captured)


def make_headers(base: dict) -> dict:
    h = {k: v for k, v in base.items()
         if k.lower() in ("authorization", "cookie", "device-id", "referer",
                          "sec-ch-ua", "sec-ch-ua-mobile", "sec-ch-ua-platform",
                          "user-agent", "accept-encoding")}
    h["browser-token"] = fresh_browser_token()
    h["content-type"] = "application/json"
    h["accept"] = "*/*"
    return h


def fetch_all_clips(base_headers: dict, user_id: str, page_size: int = 50) -> list[dict]:
    clips: list[dict] = []
    cursor = None
    page_num = 0
    session = requests.Session()

    while True:
        page_num += 1
        payload = {
            "cursor": cursor,
            "limit": page_size,
            "filters": {
                "disliked": "False",
                "trashed": "False",
                "fromStudioProject": {"presence": "False"},
                "stem": {"presence": "False"},
                "user": {"presence": "True", "userId": user_id},
            },
        }
        headers = make_headers(base_headers)
        resp = session.post(
            f"{API_BASE}/feed/v3",
            headers=headers,
            json=payload,
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        batch = data.get("clips") or []
        clips.extend(batch)
        log(f"  page {page_num}: {len(batch)} clips (total so far: {len(clips)})")

        if not data.get("has_more"):
            break
        cursor = data.get("next_cursor")
        if not cursor:
            break
        time.sleep(0.4)

    return clips


def get_user_id(base_headers: dict) -> str:
    headers = make_headers(base_headers)
    resp = requests.get(f"{API_BASE}/session/", headers=headers, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    uid = (data.get("user") or {}).get("id")
    if not uid:
        raise RuntimeError(f"Cannot get user_id from session: {data}")
    return uid


def http_download(url: str, dest: Path) -> bool:
    try:
        resp = requests.get(url, stream=True, timeout=60,
                            headers={"User-Agent": "Mozilla/5.0"})
        resp.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in resp.iter_content(65536):
                f.write(chunk)
        return dest.stat().st_size > 10_000
    except Exception as e:
        log(f"    download error: {e}")
        if dest.exists():
            dest.unlink()
        return False


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    log("Step 1: Capture Suno auth headers from browser…")
    base_headers = capture_auth_headers()

    log("Step 2: Get user ID…")
    user_id = get_user_id(base_headers)
    log(f"User ID: {user_id}")

    log("Step 3: Fetch all clips…")
    clips = fetch_all_clips(base_headers, user_id)
    log(f"\nTotal clips: {len(clips)}")

    # Categorize
    categorized: dict[str, list[dict]] = {}
    uncategorized: list[dict] = []
    for clip in clips:
        slug = infer_slug(clip)
        if slug:
            categorized.setdefault(slug, []).append(clip)
        else:
            uncategorized.append(clip)

    log(f"\nCategorized: {sum(len(v) for v in categorized.values())} | Uncategorized: {len(uncategorized)}\n")
    for slug in sorted(categorized):
        log(f"  {slug}: {len(categorized[slug])} clips")
    if uncategorized:
        log(f"\nUncategorized ({len(uncategorized)}):")
        for c in uncategorized[:10]:
            tags = (c.get("metadata") or {}).get("tags", "")
            log(f"  [{c.get('title','?')}] tags={tags!r}")

    if args.list:
        return

    log("\n=== Step 4: Download (newest 24 per variant) ===\n")
    total_saved = total_skipped = total_failed = 0

    for slug in sorted(categorized):
        holiday, variant_folder = SLUG_TO_FOLDER[slug]
        out_dir = INBOX / holiday / variant_folder
        out_dir.mkdir(parents=True, exist_ok=True)

        # Sort newest first, cap at 24
        sorted_clips = sorted(
            categorized[slug],
            key=lambda c: c.get("created_at", ""),
            reverse=True,
        )[:24]

        log(f"[{slug}] {len(sorted_clips)} clips → {holiday}/{variant_folder}/")

        for i, clip in enumerate(sorted_clips):
            title = sanitize(clip.get("title", "") or f"track_{i+1:03d}")
            audio_url = clip.get("audio_url", "")
            if not audio_url:
                log(f"  [{i+1}] {title}: no audio_url")
                total_failed += 1
                continue

            fname = f"{slug}_{i+1:03d}_{title}.mp3"
            dest = out_dir / fname
            if dest.exists():
                total_skipped += 1
                continue

            log(f"  [{i+1:02d}/{len(sorted_clips)}] {title}")
            if http_download(audio_url, dest):
                total_saved += 1
                if args.limit and total_saved >= args.limit:
                    log(f"\nReached --limit {args.limit}")
                    _finish(total_saved, total_skipped, total_failed)
                    return
            else:
                total_failed += 1
            time.sleep(0.3)

    # Uncategorized → _misc
    if uncategorized:
        misc_dir = INBOX / "_misc"
        misc_dir.mkdir(exist_ok=True)
        log(f"\n[_misc] {len(uncategorized)} clips")
        for i, clip in enumerate(uncategorized[:50]):
            title = sanitize(clip.get("title", "") or f"misc_{i+1:03d}")
            audio_url = clip.get("audio_url", "")
            if not audio_url:
                continue
            dest = misc_dir / f"misc_{i+1:03d}_{title}.mp3"
            if dest.exists():
                continue
            log(f"  [{i+1:02d}] {title}")
            http_download(audio_url, dest)
            time.sleep(0.3)

    _finish(total_saved, total_skipped, total_failed)

    # Dedup across all folders
    log("\n=== Step 5: Deduplicating ===")
    seen: dict[str, Path] = {}
    dupes = 0
    for mp3 in sorted(INBOX.rglob("*.mp3")):
        h = file_md5(mp3)
        if h in seen:
            log(f"  DUPE removed: {mp3.relative_to(INBOX)}")
            mp3.unlink()
            dupes += 1
        else:
            seen[h] = mp3
    log(f"Removed {dupes} exact duplicates.\n")

    log("=== Final count ===")
    for holiday in sorted(set(h for h, _ in SLUG_TO_FOLDER.values())):
        h_dir = INBOX / holiday
        if not h_dir.exists():
            continue
        n = sum(1 for f in h_dir.rglob("*.mp3") if not f.name.startswith("._"))
        log(f"  {holiday}: {n} songs")


def _finish(saved, skipped, failed):
    log(f"\nSaved: {saved}  Skipped: {skipped}  Failed: {failed}")


if __name__ == "__main__":
    main()
