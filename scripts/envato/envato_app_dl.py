#!/usr/bin/env python3
"""Envato app (app.envato.com) bulk downloader for the English music channel (workspace "StateVerge Music").

Uses the logged-in persistent profile (data/envato_browser_profile). Never types credentials: if the profile is
signed out it stops and asks for a manual login (see envato_assist / sign-in window).

    python3 envato_app_dl.py collect --type video --term "new york skyline" --term "manhattan night" --max 40
    python3 envato_app_dl.py run --type video --term "new york skyline" --limit 20
    python3 envato_app_dl.py run --type music --term "new york jazz" --limit 20
    python3 envato_app_dl.py status

Downloads land in ROOT/<video|music>/<term>/ and every item is logged to ROOT/tracker.csv (deduped by item uuid).
Throttled (random 10-25 s between downloads) and aborts after 3 failures in a row, to stay inside Envato's
fair-use limits. Video items are filtered to horizontal and >=1920 px wide.
"""
from __future__ import annotations

import argparse
import csv
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path

PROFILE_DIR = Path.home() / "StateVerge" / "data" / "envato_browser_profile"
ROOT = Path("/Volumes/SV_TRANSFER/envato_nyc")
TRACKER = ROOT / "tracker.csv"
WORKSPACE = "StateVerge Music"
MAX_VIDEO_MB = 500
FIELDS = ["date", "type", "term", "item_id", "title", "file", "size_mb", "width", "duration_s", "project"]
ITEM_TYPE = {"video": "stock-video", "music": "music"}
UUID_RE = re.compile(r"/search/(?:stock-video|music)/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})")


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def done_ids() -> set[str]:
    if not TRACKER.is_file():
        return set()
    with TRACKER.open(encoding="utf-8") as f:
        return {r["item_id"] for r in csv.DictReader(f)}


def append(row: dict) -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    new = not TRACKER.is_file()
    with TRACKER.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def safe(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", s).strip("_")[:60] or "x"


def open_ctx(p):
    for n in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        (PROFILE_DIR / n).unlink(missing_ok=True)
    return p.chromium.launch_persistent_context(
        str(PROFILE_DIR), headless=False, accept_downloads=True, viewport={"width": 1280, "height": 900},
        args=["--disable-blink-features=AutomationControlled", "--no-first-run"])


def search_url(kind: str, term: str) -> str:
    return f"https://app.envato.com/search?itemType={ITEM_TYPE[kind]}&term={term.replace(' ', '+')}"


def collect_ids(pg, kind: str, term: str, want: int) -> list[str]:
    pg.goto(search_url(kind, term), wait_until="domcontentloaded", timeout=45000)
    time.sleep(6)
    if pg.locator("a[href*='sign-in']").count():
        raise SystemExit("Envato 未登录：请先在窗口里手动登录")
    ids: list[str] = []
    stale = 0
    while len(ids) < want and stale < 6:
        hrefs = pg.eval_on_selector_all("a", "els=>els.map(e=>e.href)")
        before = len(ids)
        for h in hrefs:
            m = UUID_RE.search(h)
            if m and m.group(1) not in ids:
                ids.append(m.group(1))
        stale = stale + 1 if len(ids) == before else 0
        pg.mouse.wheel(0, 2200)
        time.sleep(1.6)
    return ids[:want]


def item_url(kind: str, uid: str, term: str) -> str:
    return f"https://app.envato.com/search/{ITEM_TYPE[kind]}/{uid}?itemType={ITEM_TYPE[kind]}&term={term.replace(' ', '+')}"


def parse_meta(text: str) -> dict:
    m = re.search(r"(\d{3,5})\s*x\s*(\d{3,5})\s*px", text)
    d = re.search(r"(\d+)\s+seconds?", text)
    return {"width": int(m.group(1)) if m else 0, "horizontal": "Horizontal" in text,
            "duration": int(d.group(1)) if d else 0}


def download_one(pg, kind: str, uid: str, term: str) -> str:
    pg.goto(item_url(kind, uid, term), wait_until="domcontentloaded", timeout=45000)
    time.sleep(5)
    body = pg.inner_text("body")
    if WORKSPACE not in body:
        raise SystemExit(f"当前工作区不是 {WORKSPACE}，停止（避免授权记到别的项目）")
    meta = parse_meta(body)
    if kind == "video" and not (meta["horizontal"] and meta["width"] >= 1920):
        log(f"  skip {uid[:8]} (not horizontal HD: {meta})")
        append({"date": datetime.now().isoformat(timespec="seconds"), "type": kind, "term": term, "item_id": uid,
                "title": "SKIPPED_FILTER", "file": "", "size_mb": 0, "width": meta["width"],
                "duration_s": meta["duration"], "project": ""})
        return "skipped"
    btn = pg.locator("button:has-text('Download')").first
    sz = re.search(r"Download\s*([\d.]+)\s*(MB|GB)", btn.inner_text())
    if sz and kind == "video":
        mb_label = float(sz.group(1)) * (1000 if sz.group(2) == "GB" else 1)
        if mb_label > MAX_VIDEO_MB:
            log(f"  skip {uid[:8]} (too large: {mb_label:.0f} MB)")
            append({"date": datetime.now().isoformat(timespec="seconds"), "type": kind, "term": term,
                    "item_id": uid, "title": "SKIPPED_SIZE", "file": "", "size_mb": mb_label,
                    "width": meta["width"], "duration_s": meta["duration"], "project": ""})
            return "skipped"
    with pg.expect_download(timeout=120000) as di:
        btn.click()
    d = di.value
    out_dir = ROOT / kind / safe(term)
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"{uid[:8]}_{safe(Path(d.suggested_filename).stem)}{Path(d.suggested_filename).suffix}"
    d.save_as(str(dest))
    if kind == "music" and dest.suffix.lower() == ".zip":
        import zipfile
        ex = out_dir / "audio"
        ex.mkdir(exist_ok=True)
        with zipfile.ZipFile(dest) as zf:
            for n in zf.namelist():
                if n.startswith("__MACOSX") or n.endswith("/") or Path(n).suffix.lower() not in (".mp3", ".wav"):
                    continue
                (ex / f"{uid[:8]}_{safe(Path(n).stem)}{Path(n).suffix.lower()}").write_bytes(zf.read(n))
    mb = round(dest.stat().st_size / 1e6, 1)
    append({"date": datetime.now().isoformat(timespec="seconds"), "type": kind, "term": term, "item_id": uid,
            "title": Path(d.suggested_filename).stem, "file": str(dest), "size_mb": mb, "width": meta["width"],
            "duration_s": meta["duration"], "project": WORKSPACE})
    log(f"  saved {dest.name} ({mb} MB)")
    return "saved"


def cmd_status() -> int:
    if not TRACKER.is_file():
        print("no downloads yet")
        return 0
    rows = list(csv.DictReader(TRACKER.open(encoding="utf-8")))
    saved = [r for r in rows if r["file"]]
    for k in ("video", "music"):
        s = [r for r in saved if r["type"] == k]
        print(f"{k}: {len(s)} files, {sum(float(r['size_mb']) for r in s) / 1000:.2f} GB")
    print(f"skipped by filter: {len(rows) - len(saved)}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["collect", "run", "status"])
    ap.add_argument("--type", choices=["video", "music"], default="video")
    ap.add_argument("--term", action="append", default=[])
    ap.add_argument("--max", type=int, default=40, help="max items to collect per term")
    ap.add_argument("--limit", type=int, default=20, help="max downloads this run")
    a = ap.parse_args()
    if a.cmd == "status":
        return cmd_status()
    if not a.term:
        ap.error("--term required")
    from playwright.sync_api import sync_playwright
    seen = done_ids()
    saved = fails = 0
    with sync_playwright() as p:
        ctx = open_ctx(p)
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            for term in a.term:
                ids = [i for i in collect_ids(pg, a.type, term, a.max) if i not in seen]
                log(f"term '{term}': {len(ids)} new items")
                if a.cmd == "collect":
                    continue
                for uid in ids:
                    if saved >= a.limit or fails >= 3:
                        break
                    try:
                        r = download_one(pg, a.type, uid, term)
                        seen.add(uid)
                        fails = 0
                        if r == "saved":
                            saved += 1
                            time.sleep(random.uniform(10, 25))
                    except SystemExit:
                        raise
                    except Exception as e:  # noqa: BLE001
                        fails += 1
                        log(f"  FAIL {uid[:8]}: {str(e)[:120]} ({fails}/3)")
                        time.sleep(15)
                if saved >= a.limit or fails >= 3:
                    break
        finally:
            time.sleep(2)
            ctx.close()
    log(f"done: saved {saved}, consecutive-fail stop={fails >= 3}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
