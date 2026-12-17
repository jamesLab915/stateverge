#!/usr/bin/env python3
"""Submit one Suno test song titled 'Hope' and report workspace / account signals."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts/suno"))

from playwright.sync_api import sync_playwright

import suno_batch_auto as sba
from suno_workspace import prepare_workspace, scroll_workspace_top, workspace_clip_count, workspace_top_titles

PROMPTS = REPO / "data/suno_tests/hope_test.json"
SUNO_CREATE = "https://suno.com/create"
INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")


def _page_account_hint(page) -> str:
    try:
        text = page.locator("body").inner_text(timeout=5000)
        for line in text.splitlines():
            s = line.strip()
            if s and len(s) < 40 and s[0].isalpha() and " " not in s and s not in {
                "Home", "Explore", "Create", "Studio", "Library", "Notifications",
                "Activity", "Labs", "Premier", "Pro", "Free",
            }:
                return s
    except Exception:
        pass
    return "unknown"


def _clip_titles(page) -> list[str]:
    try:
        return page.evaluate("""() => {
            const rows = Array.from(document.querySelectorAll("[data-testid='clip-row']"));
            return rows.slice(0, 12).map(r => (r.innerText || '').split('\\n')[0].trim()).filter(Boolean);
        }""")
    except Exception:
        return []


def main() -> int:
    entry = json.loads(PROMPTS.read_text())[0]
    sba.LIBRARY_ROOT = INBOX
    cat_dir = INBOX / entry["category"]
    cat_dir.mkdir(parents=True, exist_ok=True)

    print("=== Hope test submit ===")
    print(f"profile: {REPO / 'data/suno_browser_profile'}")
    print(f"inbox:   {cat_dir}")

    with sync_playwright() as p:
        session = sba.SunoSession(p)
        page = session.page
        page.goto(SUNO_CREATE, wait_until="domcontentloaded", timeout=60_000)
        time.sleep(4)
        account = _page_account_hint(page)
        before = workspace_clip_count(page)
        before_titles = workspace_top_titles(page)
        print(f"account_hint: {account}")
        print(f"workspace_clips_before: {before}")
        print(f"titles_before: {before_titles[:6]}")

        baseline = workspace_clip_count(page)
        sba.submit_prompt(page, entry, submit_index=0)
        print("submitted: OK (1 prompt → Suno generates 2 variants)")

        ready = sba.wait_for_generation(
            page,
            wait_sec=360,
            session=session,
            min_clips=2,
            baseline_clips=baseline,
            baseline_titles=before_titles,
            title_hint=entry.get("title") or "Hope",
        )
        after = workspace_clip_count(page)
        after_titles = workspace_top_titles(page)
        print(f"generation_detected: {ready}")
        print(f"workspace_clips_after: {after}")
        print(f"titles_after: {after_titles[:8]}")

        hope_hits = [t for t in after_titles if "hope" in t.lower()]
        print(f"hope_in_workspace_titles: {hope_hits or '(none on first page)'}")

        saved = []
        if ready:
            prepare_workspace(page, wait_sec=20)
            scroll_workspace_top(page)
            saved = sba.download_and_classify(page, entry["category"], n=2)
            print(f"downloaded: {[p.name for p in saved]}")
        else:
            print("download: SKIPPED (generation not confirmed)")

        shot = REPO / "scripts/suno/hope_test_result.png"
        page.screenshot(path=str(shot))
        print(f"screenshot: {shot}")
        session.close()

    print("\n--- Check on suno.com ---")
    print(f"1. Log in as the SAME account as profile hint above ({account})")
    print("2. Open Create → My Workspace OR Library")
    print("3. Search / look for a clip titled 'Hope'")
    return 0 if ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
