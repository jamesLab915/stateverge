#!/usr/bin/env python3
"""
Download the 9 missing holiday variants from Suno API into their slug folders.

Missing variants:
  autumn_a_cinematic_piano_strings
  easter_b_indie_folk_spring
  independence_day_a_patriotic_orchestral
  summer_a_tropical_pop
  summer_b_chillwave_lo_fi
  summer_c_worship_outdoor
  valentines_a_late_night_jazz
  valentines_b_contemporary_pop_ballad
  valentines_c_rb_soul
  winter_a_orchestral_snowscape
"""
from __future__ import annotations

import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import sync_playwright
from suno_api_client import SunoApiClient

INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
PROFILE_DIR = Path.home() / "StateVerge" / "data" / "suno_browser_profile"

MISSING_SLUGS = {
    "autumn_a_cinematic_piano_strings",
    "easter_b_indie_folk_spring",
    "independence_day_a_patriotic_orchestral",
    "summer_a_tropical_pop",
    "summer_b_chillwave_lo_fi",
    "summer_c_worship_outdoor",
    "valentines_a_late_night_jazz",
    "valentines_b_contemporary_pop_ballad",
    "valentines_c_rb_soul",
    "winter_a_orchestral_snowscape",
}

# Match against gpt_description_prompt (submitted style string)
STYLE_KEYWORDS: list[tuple[str, str]] = [
    ("sunlit calm ambient companion, calm",      "summer_a_tropical_pop"),
    ("sunlit calm ambient companion, cozy",      "summer_b_chillwave_lo_fi"),
    ("sunlit calm ambient companion, deep rest", "summer_c_worship_outdoor"),
    ("sunlit calm ambient companion",            "summer_a_tropical_pop"),
    ("warm intimate ambient companion, calm",    "valentines_a_late_night_jazz"),
    ("warm intimate ambient companion, cozy",    "valentines_b_contemporary_pop_ballad"),
    ("warm intimate ambient companion, deep rest","valentines_c_rb_soul"),
    ("warm intimate ambient companion",          "valentines_a_late_night_jazz"),
    ("melancholic fall ambient companion, calm", "autumn_a_cinematic_piano_strings"),
    ("melancholic fall ambient companion",       "autumn_a_cinematic_piano_strings"),
    ("crystalline sleep ambient companion, calm","winter_a_orchestral_snowscape"),
    ("crystalline sleep ambient companion",      "winter_a_orchestral_snowscape"),
    ("reflective patriotic ambient companion",   "independence_day_a_patriotic_orchestral"),
    ("spring renewal ambient companion, cozy",   "easter_b_indie_folk_spring"),
    ("spring renewal ambient companion, calm",   "easter_a_sacred_choral"),
]


def log(msg: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def infer_slug(clip: dict) -> str | None:
    meta = clip.get("metadata") or {}
    gdp = (meta.get("gpt_description_prompt") or "").lower()
    for kw, slug in STYLE_KEYWORDS:
        if kw in gdp:
            return slug if slug in MISSING_SLUGS else None
    return None


def sanitize(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip()[:80]


def http_download(url: str, dest: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as out:
            while chunk := resp.read(65536):
                out.write(chunk)
        return dest.stat().st_size > 10_000
    except Exception as e:
        log(f"  HTTP error: {e}")
        if dest.exists():
            dest.unlink()
        return False


def main() -> None:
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

        log("Connecting to Suno…")
        client = SunoApiClient(page, ctx.request)
        client.bootstrap()
        log(f"User: {client.user_id}")

        log("Fetching all clips (may take 1-2 min)…")
        all_clips = client.fetch_all_clips(page_size=50)
        log(f"Total clips on Suno: {len(all_clips)}")

        # Group by missing slug
        by_slug: dict[str, list[dict]] = {s: [] for s in MISSING_SLUGS}
        for clip in all_clips:
            slug = infer_slug(clip)
            if slug:
                by_slug[slug].append(clip)

        log("\n=== Matched clips per missing variant ===")
        for slug in sorted(by_slug):
            log(f"  {slug}: {len(by_slug[slug])} clips")

        log("\n=== Downloading (newest 24 per variant) ===")
        total_saved = total_skipped = total_failed = 0

        for slug in sorted(by_slug):
            clips = sorted(
                by_slug[slug],
                key=lambda c: c.get("created_at", ""),
                reverse=True,
            )[:24]

            if not clips:
                log(f"  [{slug}] — no clips found, skipping")
                continue

            out_dir = INBOX / slug
            out_dir.mkdir(parents=True, exist_ok=True)
            log(f"\n[{slug}] {len(clips)} clips → {out_dir.name}/")

            for i, clip in enumerate(clips, 1):
                title = sanitize(clip.get("title", "") or f"track_{i:03d}")
                audio_url = clip.get("audio_url", "")
                if not audio_url:
                    total_failed += 1
                    continue

                fname = f"{slug}_{i:03d}_{title}.mp3"
                dest = out_dir / fname
                if dest.exists():
                    total_skipped += 1
                    continue

                ok = http_download(audio_url, dest)
                if ok:
                    total_saved += 1
                    log(f"  [{i:02d}/{len(clips)}] {title} ✓")
                else:
                    total_failed += 1
                    log(f"  [{i:02d}/{len(clips)}] {title} FAILED")
                time.sleep(0.4)

        ctx.close()

    log(f"\n=== Done ===")
    log(f"Saved: {total_saved}  Skipped: {total_skipped}  Failed: {total_failed}")

    log("\n=== Final status ===")
    for slug in sorted(MISSING_SLUGS):
        d = INBOX / slug
        n = sum(1 for f in d.glob("*.mp3") if not f.name.startswith("._")) if d.exists() else 0
        status = "OK" if n >= 12 else ("LOW" if n > 0 else "EMPTY")
        log(f"  [{status}] {slug}: {n} songs")


if __name__ == "__main__":
    main()
