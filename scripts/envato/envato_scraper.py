#!/usr/bin/env python3
"""
Envato Elements – Audio Scraper  (StateVerge NYC Annual Plan)

⚠️  Legacy scraper (search crawl often loops / fails). Prefer envato_dl.py.

Usage (recommended):
  python3 envato_dl.py manifest build --pack sleep_music
  python3 envato_dl.py run --pack sleep_music
  python3 envato_assist.py session --category sleep_spa   # manual + inbox

Legacy:
  python3 envato_scraper.py --batch sleep_batch_01
  python3 envato_scraper.py --inspect
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus

from playwright.sync_api import Page, sync_playwright

# ── Paths ─────────────────────────────────────────────────────────────────────
PROFILE_DIR  = Path.home() / "StateVerge" / "data" / "envato_browser_profile"
INBOX_DIR    = Path("/Volumes/SV_CACHE/inbox/envato")
AUDIO_ROOT   = Path("/Volumes/SV_TRANSFER/04_AUDIO")
MUSIC_ROOT   = Path("/Volumes/SV_CACHE/04_AUDIO/envato_music")
SFX_ROOT     = AUDIO_ROOT / "envato_sfx"
LICENSES_DIR = AUDIO_ROOT / "envato_licenses"
LOGS_DIR     = AUDIO_ROOT / "envato_download_logs"
TRACKER_CSV  = LOGS_DIR / "envato_download_tracker.csv"
CONFIG_FILE    = Path(__file__).parent / "envato_config.json"
SELECTORS_FILE = Path(__file__).parent / "envato_selectors.json"
INSPECT_DUMP   = Path(__file__).parent / "inspect_dump.json"

AUDIO_EXTS   = {".mp3", ".wav", ".m4a", ".flac", ".aac", ".aiff", ".aif"}
ENVATO_BASE  = "https://app.envato.com"
ELEMENTS_BASE = "https://elements.envato.com"
SFX_SEARCH   = "https://app.envato.com/sfx"
MUSIC_SEARCH = "https://app.envato.com/music"
ELEMENTS_SFX_SEARCH = f"{ELEMENTS_BASE}/sound-effects/search"
ELEMENTS_MUSIC_SEARCH = f"{ELEMENTS_BASE}/audio/royalty-free-music/search"

EXTRACT_LINKS_JS = """() => {
    const out = [];
    const seen = new Set();
    const add = (href, title) => {
        if (!href) return;
        let full = href;
        if (href.startsWith('/')) full = location.origin + href;
        if (!full.includes('envato.com')) return;
        if (seen.has(full)) return;
        seen.add(full);
        out.push({ href: full, title: (title || '').split('\\n')[0].trim() });
    };
    const slugRe = /\\/([a-z0-9][a-z0-9-]*-[A-Z0-9]{6,8})\\/?$/;
    const uuidRe = /\\/(music|sfx)\\/([0-9a-f-]{36})/i;
    document.querySelectorAll('a[href]').forEach(a => {
        const h = a.getAttribute('href') || '';
        const t = (a.innerText || a.textContent || '').trim();
        if (uuidRe.test(h)) add(h, t);
        else if (slugRe.test(h)) add(h, t);
        else if (slugRe.test(h.replace(/^https?:\\/\\/[^/]+/, ''))) add(h, t);
    });
    document.querySelectorAll('[data-testid="button-download"], [data-testid="download-button"]').forEach(btn => {
        let node = btn.parentElement;
        for (let i = 0; i < 12 && node; i++, node = node.parentElement) {
            const links = node.querySelectorAll('a[href]');
            for (const a of links) {
                const h = a.getAttribute('href') || '';
                const tail = h.split('/').pop() || '';
                if (/^[a-z0-9][a-z0-9-]*-[A-Z0-9]{6,8}$/i.test(tail)) {
                    add(h, a.innerText || a.textContent || '');
                    break;
                }
            }
        }
    });
    return out;
}"""

# ── Avoid keywords (titles containing these → skip) ───────────────────────────
AVOID_WORDS = {
    "vocal", "vocals", "voice", "singing", "lyric", "lyrics",
    "pop", "hip hop", "hiphop", "hip", "trap", "rnb", "r&b", "rap",
    "swagger", "beats", "underground", "race",
    "sonata", "allegro", "mozart", "symphony", "classical", "beethoven", "bach",
    "epic", "trailer", "cinematic hit", "dramatic",
    "corporate", "upbeat", "logo", "intro", "sting",
    "sports", "edm", "drop", "choir",
    "children", "kids", "funny", "comedy",
    "horror", "scary", "tension",
    "venezuela", "illadelph", "downtown",
}

# Category title hints — SFX rows should match at least one hint on the detail page.
CATEGORY_HINTS: dict[str, set[str]] = {
    "water_clean": {
        "water", "stream", "flow", "fountain", "river", "lake", "pond",
        "creek", "brook", "babbling", "rain", "drip", "pour", "splash",
        "ambience", "ambient", "nature",
    },
    "ocean_waves": {
        "ocean", "wave", "sea", "beach", "surf", "coast", "shore", "tide", "ambience",
    },
    "rain_soft": {"rain", "drizzle", "shower", "ambience", "storm"},
    "night_ambience": {"night", "cricket", "owl", "ambience", "quiet", "city"},
    "ferry_ambience": {"ferry", "boat", "harbor", "harbour", "vessel", "engine", "water"},
    "ambient_pad_drone": {
        "ambient", "ambience", "pad", "drone", "texture", "atmospheric", "atmosphere",
    },
    "sleep_spa": {
        "sleep", "spa", "dream", "calm", "peace", "relax", "heal", "gentle", "soft",
        "ambient", "meditation",
    },
    "meditation_zen": {"zen", "meditation", "yoga", "mindful", "bowl", "ambient", "calm"},
    "soft_piano": {"piano", "keys", "gentle", "soft", "calm", "peaceful"},
    "soft_guitar": {"guitar", "acoustic", "gentle", "soft", "calm"},
}

CATEGORY_BLOCK: dict[str, set[str]] = {
    "water_clean": {"thunder", "hip", "swagger", "beat", "sonata", "allegro", "mozart"},
    "rain_soft": {"thunder", "lightning", "hip", "swagger"},
    "ocean_waves": {"storm", "hurricane", "thunder"},
    "sleep_spa": {"hip", "swagger", "race", "prom", "sing"},
}

PICKS_FILE = Path(__file__).parent / "envato_curated_picks.json"
BATCH_FILES: dict[str, Path] = {
    "sleep_batch_01": Path(__file__).parent / "envato_sleep_batch_01.json",
    "sleep_batch_02": Path(__file__).parent / "envato_sleep_batch_02.json",
}

CSV_FIELDS = [
    "download_date", "category", "root",
    "item_id", "item_title", "item_url",
    "local_filename", "local_path",
    "license_file", "project_name",
    "used_in_video", "content_id_status", "notes",
]

# ── Logging ───────────────────────────────────────────────────────────────────
def log(msg: str, indent: int = 0):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {'  ' * indent}{msg}", flush=True)


def _pause_interactive(prompt: str) -> None:
    if sys.stdin.isatty():
        input(prompt)
    else:
        log("(非交互模式，跳过等待)")

# ── Helpers ────────────────────────────────────────────────────────────────────
def load_selectors() -> dict:
    if not SELECTORS_FILE.exists():
        return {}
    try:
        return json.loads(SELECTORS_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        log(f"⚠️  无法读取 selectors 配置: {e}")
        return {}

def _migrate_tracker_if_needed():
    if not TRACKER_CSV.exists():
        with TRACKER_CSV.open("w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=CSV_FIELDS).writeheader()
        log(f"✅  新建 tracker: {TRACKER_CSV}")
        return

    first_line = TRACKER_CSV.read_text(encoding="utf-8").splitlines()[0].strip()
    if first_line == ",".join(CSV_FIELDS):
        return

    with TRACKER_CSV.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        with TRACKER_CSV.open("w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=CSV_FIELDS).writeheader()
        log(f"✅  已升级 tracker 表头 → {TRACKER_CSV.name}")
        return

    migrated: list[dict] = []
    for r in rows:
        migrated.append({
            "download_date":     r.get("download_date") or r.get("date", ""),
            "category":          r.get("category", ""),
            "root":              r.get("root", ""),
            "item_id":           r.get("item_id", ""),
            "item_title":        r.get("item_title", ""),
            "item_url":          r.get("item_url") or r.get("envato_item_url", ""),
            "local_filename":    r.get("local_filename") or r.get("new_filename", ""),
            "local_path":        r.get("local_path", ""),
            "license_file":      r.get("license_file", ""),
            "project_name":      r.get("project_name", "StateVerge NYC"),
            "used_in_video":     r.get("used_in_video", ""),
            "content_id_status": r.get("content_id_status", "pending"),
            "notes":             r.get("notes", ""),
        })
    with TRACKER_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(migrated)
    log(f"✅  已迁移 tracker 记录 {len(migrated)} 条 → 新表头")

def ensure_dirs():
    for d in (PROFILE_DIR, INBOX_DIR, MUSIC_ROOT, SFX_ROOT, LICENSES_DIR, LOGS_DIR):
        d.mkdir(parents=True, exist_ok=True)
    _migrate_tracker_if_needed()

def get_category_dir(category: str, root: str) -> Path:
    base = MUSIC_ROOT if root == "music" else SFX_ROOT
    d = base / category
    d.mkdir(parents=True, exist_ok=True)
    return d

def count_existing(category: str, root: str) -> int:
    d = (MUSIC_ROOT if root == "music" else SFX_ROOT) / category
    if not d.exists():
        return 0
    return sum(
        1 for f in d.iterdir()
        if f.is_file()
        and not f.name.startswith("._")
        and f.suffix.lower() in AUDIO_EXTS
    )

def _clear_locks():
    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        (PROFILE_DIR / name).unlink(missing_ok=True)

def _safe_filename(s: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", s).strip()[:70]

def _extract_item_id(url: str) -> str:
    """UUID (app.envato.com) or trailing slug ID (elements.envato.com)."""
    slug = url.rstrip("/").split("/")[-1]
    if re.match(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", slug):
        return slug
    m = re.search(r"-([A-Z0-9]{6,8})$", slug)
    if m:
        return m.group(1)
    m = re.search(r"[A-Z0-9]{6,10}$", slug)
    return m.group(0) if m else slug[-12:]

def _normalize_item_url(href: str) -> str:
    if href.startswith("http"):
        return href.split("?")[0].rstrip("/")
    base = ELEMENTS_BASE if href.startswith("/") and "elements" not in href else ENVATO_BASE
    if href.startswith("/"):
        return (ELEMENTS_BASE if "sound-effects" in href or re.search(r"/[a-z0-9].*-[A-Z0-9]{6,8}$", href) else ENVATO_BASE) + href
    return href.split("?")[0].rstrip("/")

def _make_search_query(query: str, prefer_loop: bool) -> str:
    q = query.strip()
    if prefer_loop and "loop" not in q.lower():
        q = f"{q} loop"
    return q

def _evaluate_safe(page: Page, js: str, retries: int = 3):
    last_err = None
    for attempt in range(retries):
        try:
            page.wait_for_load_state("domcontentloaded", timeout=10_000)
            return page.evaluate(js)
        except Exception as e:
            last_err = e
            if "destroyed" in str(e).lower() and attempt < retries - 1:
                time.sleep(1.5)
                continue
            raise
    raise last_err  # pragma: no cover

def _build_search_urls(query: str, root: str, sort: str, page_num: int,
                       selectors: dict) -> list[str]:
    cfg = selectors.get("search", {})
    q = quote_plus(query)
    page_s = str(page_num)
    urls: list[str] = []

    if root == "sfx":
        # app.envato UUID search is unreliable for SFX — Elements slug IDs only.
        urls.extend([
            f"{cfg.get('elements_sfx_search', ELEMENTS_SFX_SEARCH)}?term={q}&page={page_s}",
            f"{ELEMENTS_BASE}/sound-effects/nature-sounds/water?search={q}",
            f"{ELEMENTS_BASE}/sound-effects/nature-sounds/rain?search={q}",
        ])
    else:
        # One stable Elements search URL per page — extra URLs only repeat navigation.
        urls.append(
            f"{cfg.get('elements_music_search', ELEMENTS_MUSIC_SEARCH)}?term={q}&page={page_s}"
        )

    if sort and sort != "trending":
        urls = [f"{u}&sort={quote_plus(sort)}" for u in urls]
    # de-dupe preserving order
    seen: set[str] = set()
    out: list[str] = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out

def _search_via_ui(page: Page, query: str, root: str) -> bool:
    base = SFX_SEARCH if root == "sfx" else MUSIC_SEARCH
    try:
        page.goto(base, wait_until="domcontentloaded", timeout=30_000)
        time.sleep(2)
    except Exception:
        return False

    search_selectors = [
        'input[type="search"]',
        'input[placeholder*="Search" i]',
        'input[placeholder*="search" i]',
        '[data-testid*="search"] input',
        'input[name="q"]',
        'input[name="search"]',
        'input[name="terms"]',
    ]
    for sel in search_selectors:
        try:
            inp = page.locator(sel).first
            if not inp.is_visible(timeout=2000):
                continue
            inp.click()
            inp.fill(query)
            page.keyboard.press("Enter")
            time.sleep(3)
            try:
                page.wait_for_load_state("networkidle", timeout=10_000)
            except Exception:
                pass
            return True
        except Exception:
            pass
    return False

def _wait_for_results(page: Page):
    for sel in [
        '[data-testid="button-download"]',
        '[data-testid="download-button"]',
        'a[href*="-"]',
        '[class*="Item"]',
        '[data-testid*="item"]',
    ]:
        try:
            page.wait_for_selector(sel, timeout=8_000)
            return
        except Exception:
            pass
    time.sleep(2)


def _scroll_results(page: Page):
    try:
        page.evaluate("""() => {
            window.scrollTo(0, document.body.scrollHeight);
            document.querySelectorAll('[class*="scroll"], main').forEach(el => {
                if (el.scrollHeight > el.clientHeight + 40) el.scrollTop = el.scrollHeight;
            });
        }""")
        time.sleep(1.2)
    except Exception:
        pass

def _title_is_ok(title: str) -> bool:
    t = title.lower()
    for w in AVOID_WORDS:
        if " " in w or "-" in w:
            if w in t:
                return False
            continue
        # Whole-word only — avoids false hits (e.g. "hip" inside "ship", "shipyard").
        if re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", t):
            return False
    return True

def _category_fits(category: str, root: str, title: str) -> bool:
    t = title.lower()
    if not _title_is_ok(title):
        return False
    for w in CATEGORY_BLOCK.get(category, set()):
        if w in t:
            return False
    hints = CATEGORY_HINTS.get(category)
    if not hints:
        return True
    if any(h in t for h in hints):
        return True
    # Allow explicit loop/ambience SFX even if title is short e.g. "Water"
    if root == "sfx" and len(t.split()) <= 3 and any(x in t for x in ("water", "rain", "ocean", "wave")):
        return True
    return False

def _is_elements_item_url(url: str) -> bool:
    return "elements.envato.com" in url and bool(re.search(r"-[A-Z0-9]{6,8}$", url))

def _is_app_item_url(url: str) -> bool:
    return "app.envato.com" in url and bool(
        re.search(r"/(music|sfx)/[0-9a-f-]{36}", url, re.I)
    )

def _url_allowed_for_root(url: str, root: str) -> bool:
    # Elements slug URLs only — app.envato.com UUID links repeat the same few
    # items and often fail to download reliably.
    return _is_elements_item_url(url)


def _item_already_acquired(item_id: str, item_url: str = "") -> bool:
    if _tracker_has_item(item_id, item_url):
        return True
    if not TRACKER_CSV.exists():
        return False
    needle = item_id.lower()
    with TRACKER_CSV.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if needle and needle in (row.get("local_filename") or "").lower():
                return True
            if needle and needle in (row.get("local_path") or "").lower():
                return True
    return False

def load_curated_picks(category: str | None = None, tier: str | None = None) -> list[dict]:
    if not PICKS_FILE.exists():
        return []
    data = json.loads(PICKS_FILE.read_text(encoding="utf-8"))
    picks = data.get("picks", [])
    if category:
        picks = [p for p in picks if p.get("category") == category]
    if tier:
        picks = [p for p in picks if p.get("tier", "").upper() == tier.upper()]
    return picks

def load_batch(batch_id: str) -> dict:
    path = BATCH_FILES.get(batch_id)
    if not path or not path.exists():
        known = ", ".join(BATCH_FILES.keys())
        raise SystemExit(f"❌  Unknown batch '{batch_id}'. Available: {known}")
    return json.loads(path.read_text(encoding="utf-8"))

def _tracker_has_item(item_id: str, item_url: str) -> bool:
    if not TRACKER_CSV.exists():
        return False
    with TRACKER_CSV.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row.get("item_id") == item_id:
                return True
            if item_url and row.get("item_url", "").rstrip("/") == item_url.rstrip("/"):
                return True
    return False

def run_batch(page: Page, batch_id: str, project_name: str,
              selectors: dict | None, limit: int | None):
    data = load_batch(batch_id)
    tracks = data.get("tracks", [])
    if limit:
        tracks = tracks[:limit]

    log(f"\n{'═' * 58}")
    log(f"  📦  {data.get('name', batch_id)}")
    log(f"  共 {len(tracks)} 首 | 项目: {project_name}")
    log(f"  SFX bed ~{data.get('mix_default', {}).get('sfx_bed', '65-75%')}  +  pad/music ~{data.get('mix_default', {}).get('pad_or_music', '25-35%')}")
    log(f"{'═' * 58}")

    saved = skipped = failed = 0
    for track in tracks:
        n = track.get("n", "?")
        url = track.get("url", "")
        item_id = track.get("item_id", "")
        cat = track.get("category", "")
        root = track.get("root", "sfx")
        title = track.get("title", "")

        if _tracker_has_item(item_id, url):
            log(f"  [{n}] ⏭️  已在 CSV: {title} ({item_id})", indent=1)
            skipped += 1
            continue

        seq = count_existing(cat, root) + 1
        recipe = track.get("recipe")
        tag = f"recipe {recipe}" if recipe else "spare"
        log(f"  [{n}/{len(tracks)}] {title}  ({tag}) …", indent=1)
        row = download_item(page, url, cat, root, seq, project_name, selectors,
                            trust_curated=True)
        if row:
            note = f"batch:{batch_id}"
            if recipe:
                note += f";recipe:{recipe};layer:{track.get('layer','')}"
            row["notes"] = note
            _append_tracker(row)
            saved += 1
        else:
            failed += 1
        time.sleep(2.5)

    log(f"\n✅  Batch 完成: 新下载 {saved} | 跳过 {skipped} | 失败 {failed}")

SLEEP_MUSIC_CATEGORIES = (
    "ambient_pad_drone",
    "sleep_spa",
    "meditation_zen",
    "soft_piano",
    "soft_guitar",
)


def run_sleep_music_pack(
    page: Page,
    project_name: str,
    selectors: dict | None,
    config: list[dict],
    limit: int | None = None,
):
    """One browser session: batches → curated → search (music only)."""
    log("\n🌙  Sleep music pack — 单会话下载（不重复开浏览器）")
    for batch_id in ("sleep_batch_01", "sleep_batch_02"):
        run_batch(page, batch_id, project_name, selectors, limit=limit)

    music_entries = [
        e for e in config
        if e.get("category") in SLEEP_MUSIC_CATEGORIES and e.get("root") == "music"
    ]
    for entry in music_entries:
        try:
            run_category(
                page, entry, project_name, limit=limit,
                selectors=selectors, curated_first=True, search=False,
            )
        except Exception as e:
            log(f"❌  [{entry['category']}] curated: {e}")

    for entry in music_entries:
        if count_existing(entry["category"], entry.get("root", "music")) >= entry["target"]:
            continue
        try:
            run_category(
                page, entry, project_name, limit=limit,
                selectors=selectors, curated_first=False, search=True,
            )
        except Exception as e:
            log(f"❌  [{entry['category']}] search: {e}")

def _extract_audio_from_zip(zip_path: Path) -> Path | None:
    import zipfile
    extract_dir = zip_path.parent / f"_unzip_{zip_path.stem}_{int(time.time())}"
    extract_dir.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)
        candidates = [
            p for p in extract_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in AUDIO_EXTS and not p.name.startswith("._")
        ]
        if not candidates:
            return None
        candidates.sort(key=lambda p: p.stat().st_size, reverse=True)
        best = candidates[0]
        out = zip_path.with_suffix(best.suffix)
        shutil.move(str(best), str(out))
        return out
    finally:
        shutil.rmtree(extract_dir, ignore_errors=True)
        zip_path.unlink(missing_ok=True)

def _append_tracker(row: dict):
    with TRACKER_CSV.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        w.writerow(row)

# ── Browser ────────────────────────────────────────────────────────────────────
def launch_browser(p):
    _clear_locks()
    log("启动 Chromium (Envato persistent profile) …")
    return p.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE_DIR),
        headless=False,
        accept_downloads=True,
        downloads_path=str(INBOX_DIR),
        viewport={"width": 1440, "height": 900},
        args=["--disable-blink-features=AutomationControlled", "--no-first-run"],
    )

def _selector_list(selectors: dict, key: str, defaults: list[str]) -> list[str]:
    raw = selectors.get(key, defaults)
    if isinstance(raw, str):
        return [raw]
    return list(raw or defaults)

def _build_search_url(base: str, query: str, sort: str, page_num: int, selectors: dict) -> str:
    cfg = selectors.get("search", {})
    q_key = cfg.get("query_param", "q")
    sort_key = cfg.get("sort_param", "sort")
    page_key = cfg.get("page_param", "page")
    return f"{base}?{q_key}={quote_plus(query)}&{sort_key}={sort}&{page_key}={page_num}"

def _dump_page_controls(page: Page) -> dict:
    return page.evaluate("""() => {
        const pick = (el) => ({
            tag: el.tagName.toLowerCase(),
            text: (el.innerText || el.textContent || '').trim().slice(0, 120),
            testid: el.getAttribute('data-testid') || '',
            aria: el.getAttribute('aria-label') || '',
            href: el.getAttribute('href') || '',
            type: el.getAttribute('type') || '',
            classes: (el.className || '').toString().slice(0, 120),
            visible: !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length),
        });
        const out = { url: location.href, title: document.title, buttons: [], links: [], dialogs: [] };
        document.querySelectorAll('button, [role="button"], a').forEach(el => {
            const text = (el.innerText || el.textContent || '').toLowerCase();
            const aria = (el.getAttribute('aria-label') || '').toLowerCase();
            const testid = (el.getAttribute('data-testid') || '').toLowerCase();
            const hit = /download|license|project|continue|confirm/.test(text + ' ' + aria + ' ' + testid);
            if (!hit) return;
            const item = pick(el);
            if (item.tag === 'a') out.links.push(item);
            else out.buttons.push(item);
        });
        document.querySelectorAll('[role="dialog"], [class*="modal" i], [class*="Modal"]').forEach(el => {
            out.dialogs.push({
                tag: el.tagName.toLowerCase(),
                testid: el.getAttribute('data-testid') || '',
                classes: (el.className || '').toString().slice(0, 120),
                text: (el.innerText || '').trim().slice(0, 200),
            });
        });
        return out;
    }""")

def _print_inspect_dump(dump: dict):
    log(f"URL: {dump.get('url', '')}")
    log(f"Title: {dump.get('title', '')}")
    for label, items in (("BUTTONS", dump.get("buttons", [])),
                          ("LINKS", dump.get("links", [])),
                          ("DIALOGS", dump.get("dialogs", []))):
        if not items:
            continue
        log(f"── {label} ──")
        for i, el in enumerate(items, 1):
            bits = [f"[{i}] <{el.get('tag')}>"]
            if el.get("testid"):
                bits.append(f"data-testid='{el['testid']}'")
            if el.get("aria"):
                bits.append(f"aria-label='{el['aria']}'")
            if el.get("text"):
                bits.append(f"text='{el['text'][:80]}'")
            if el.get("href"):
                bits.append(f"href='{el['href'][:80]}'")
            log("  " + " | ".join(bits))

def run_inspect(page: Page, selectors: dict):
    log("🔍  inspect 模式 — Envato Elements")
    log("步骤:")
    log("  1. 如未登录，先在浏览器登录 Envato Elements", indent=1)
    log("  2. 打开任意 SFX 或 Music 详情页", indent=1)
    log("  3. 点击 Download，观察 license 弹窗", indent=1)
    log("  4. 回到终端按 Enter → 保存 DOM 扫描结果", indent=1)
    log("  5. 把 data-testid / aria-label 写入 envato_selectors.json", indent=1)

    sample = f"{ELEMENTS_SFX_SEARCH}?term={quote_plus('gentle water loop')}"
    page.goto(sample, wait_until="domcontentloaded", timeout=30_000)
    time.sleep(2)

    log("\n── 初始页面扫描 ──")
    _print_inspect_dump(_dump_page_controls(page))

    input("\n请在浏览器中：进入 SFX/Music 详情页 → 点 Download → 看 license 弹窗\n完成后回到终端按 Enter … ")

    dump = _dump_page_controls(page)
    log("\n── 最终页面扫描 ──")
    _print_inspect_dump(dump)
    INSPECT_DUMP.write_text(json.dumps(dump, indent=2, ensure_ascii=False), encoding="utf-8")
    shot = Path(__file__).parent / "inspect_screenshot.png"
    page.screenshot(path=str(shot), full_page=True)
    log(f"\n✅  已保存: {INSPECT_DUMP.name}")
    log(f"✅  截图: {shot.name}")
    log("请把确认的 selector 写入 envato_selectors.json 后试跑:")
    log("  python3 envato_scraper.py --category water_clean --limit 5")

def ensure_logged_in(page: Page):
    log("检查 Envato Elements 登录状态 …")
    page.goto(ENVATO_BASE, wait_until="domcontentloaded", timeout=30_000)
    try:
        page.wait_for_load_state("networkidle", timeout=8000)
    except Exception:
        pass
    time.sleep(2)
    for sel in ["a[href*='sign-in']", "button:has-text('Sign in')",
                "text=Sign in", "text=Log in"]:
        try:
            if page.locator(sel).first.is_visible(timeout=1500):
                log("⚠️  请在浏览器中登录 Envato Elements，完成后按 Enter …")
                _pause_interactive("")
                return
        except Exception:
            pass
    log("✅  已登录 Envato Elements。")

# ── License modal ──────────────────────────────────────────────────────────────
def handle_license_modal(page: Page, project_name: str, selectors: dict | None = None) -> bool:
    """
    Envato Elements shows a project-selection modal before download.
    Tries to select or create 'StateVerge NYC', then confirms.
    Returns True if modal was handled.
    """
    selectors = selectors or {}
    modal_cfg = selectors.get("license_modal", {})
    dialog_sel = modal_cfg.get("dialog", "[role='dialog'], [class*='Modal'], [class*='modal']")

    try:
        page.wait_for_selector(dialog_sel, timeout=4000)
        time.sleep(0.8)
    except Exception:
        return False  # No modal

    log(f"    📋  检测到 license 弹窗，选择项目: {project_name} …", indent=3)

    project_selectors = modal_cfg.get("project_input", [
        "input[placeholder*='project']",
        "input[placeholder*='Project']",
        "input[name*='project']",
        "[data-testid*='project'] input",
        "input[class*='project']",
    ])
    for sel in project_selectors:
        try:
            inp = page.locator(sel).first
            if inp.is_visible(timeout=1500):
                inp.fill(project_name)
                time.sleep(0.5)
                # Try to select autocomplete suggestion
                try:
                    page.locator(f"text={project_name}").first.click(timeout=2000)
                except Exception:
                    pass
                break
        except Exception:
            pass

    # Try dropdown select
    dropdown_selectors = [
        f"option:has-text('{project_name}')",
        f"[role='option']:has-text('{project_name}')",
        "select[name*='project']",
    ]
    for sel in dropdown_selectors:
        try:
            el = page.locator(sel).first
            if el.is_visible(timeout=1500):
                el.click()
                time.sleep(0.3)
                break
        except Exception:
            pass

    confirm_selectors = modal_cfg.get("confirm_button", [
        "button:has-text('Download')",
        "button:has-text('License & Download')",
        "button:has-text('Continue')",
        "button:has-text('Confirm')",
        "[data-testid='download-confirm']",
        "[data-testid*='submit']",
    ])
    for sel in confirm_selectors:
        try:
            btn = page.locator(sel).first
            if btn.is_visible(timeout=2000):
                btn.click()
                time.sleep(1.2)
                log("    ✅  license 弹窗已确认。", indent=3)
                return True
        except Exception:
            pass

    log("    ⚠️  无法自动处理 license 弹窗，尝试继续 …", indent=3)
    return False

# ── License PDF download ───────────────────────────────────────────────────────
def try_download_license_pdf(page: Page, item_id: str, item_title: str,
                             selectors: dict | None = None) -> Path | None:
    """
    After licensing an item, try to download the license certificate PDF.
    Envato Elements usually shows a "Download license" link after confirming.
    """
    safe = _safe_filename(item_title)
    hint = f"license_{item_id}_{safe}.pdf"

    pdf_selectors = _selector_list(selectors or {}, "license_pdf", [
        "a:has-text('Download license')",
        "a:has-text('License certificate')",
        "button:has-text('Download license')",
        "[data-testid*='license-download']",
        "a[href*='license']",
        "a[href*='.pdf']",
    ])
    for sel in pdf_selectors:
        try:
            el = page.locator(sel).first
            if el.is_visible(timeout=2000):
                pdf_inbox = INBOX_DIR / hint
                with page.expect_download(timeout=15_000) as dl:
                    el.click()
                dl_obj = dl.value
                name = dl_obj.suggested_filename or hint
                dest = LICENSES_DIR / name
                if dest.exists():
                    dest = LICENSES_DIR / f"{dest.stem}_{item_id}{dest.suffix}"
                dl_obj.save_as(str(dest))
                log(f"    📄  License PDF: {dest.name}", indent=3)
                return dest
        except Exception:
            pass
    return None

# ── Save audio download ────────────────────────────────────────────────────────
def _save_download(page: Page, trigger_fn, hint: str = "") -> Path | None:
    try:
        with page.expect_download(timeout=60_000) as dl_info:
            trigger_fn()
        dl   = dl_info.value
        name = dl.suggested_filename or hint or "envato_audio"
        dest = INBOX_DIR / name
        if dest.exists():
            dest = INBOX_DIR / f"{dest.stem}_{int(time.time())}{dest.suffix}"
        dl.save_as(str(dest))
        return dest
    except Exception as e:
        log(f"      _save_download error: {e}", indent=4)
        return None

# ── Download single item ───────────────────────────────────────────────────────
def download_item(page: Page, item_url: str, category: str,
                  root: str, seq: int, project_name: str,
                  selectors: dict | None = None,
                  trust_curated: bool = False) -> dict | None:
    """
    Visit item detail page, license it to project_name,
    download audio + license PDF, move to category folder.
    Returns a tracker row dict or None on failure.
    """
    item_id = _extract_item_id(item_url)
    if _item_already_acquired(item_id, item_url):
        log(f"    ⏭️  已下载过 ({item_id})，跳过", indent=3)
        return None
    try:
        page.goto(item_url, wait_until="domcontentloaded", timeout=30_000)
        try:
            page.wait_for_load_state("networkidle", timeout=8000)
        except Exception:
            pass
        time.sleep(2)

        # Grab item title
        title = ""
        try:
            title = page.locator("h1").first.inner_text(timeout=3000).strip()
        except Exception:
            try:
                title = page.title().split("|")[0].split("-")[0].strip()
            except Exception:
                pass
        if not title:
            title = f"item_{item_id}"
        safe_title = _safe_filename(title)

        if trust_curated:
            if not _title_is_ok(title):
                log(f"    ⏭️  跳过（黑名单标题）: {title}", indent=3)
                return None
        elif not _category_fits(category, root, title):
            log(f"    ⏭️  跳过（标题不符合 {category}）: {title}", indent=3)
            return None

        selectors = selectors or {}
        dl_selectors = _selector_list(selectors, "download_button", [
            "[data-testid='button-download']",
            "button[data-testid='download-button']",
            "button[aria-label*='Download']",
            "button[class*='DownloadButton']",
            "button[class*='download-button']",
            "button:has-text('Download')",
            "a[data-testid*='download']",
        ])

        dl_path = None

        # Attempt 1: click → download fires directly (no modal)
        for sel in dl_selectors:
            try:
                btn = page.locator(sel).first
                if not btn.is_visible(timeout=2000):
                    continue
                dl_path = _save_download(
                    page, lambda s=sel: page.locator(s).first.click()
                )
                if dl_path:
                    break
            except Exception:
                pass

        # Attempt 2: modal appeared → handle it, then download
        if not dl_path:
            if handle_license_modal(page, project_name, selectors):
                time.sleep(1)
                for sel in dl_selectors:
                    dl_path = _save_download(
                        page, lambda s=sel: page.locator(s).first.click()
                    )
                    if dl_path:
                        break

        if not dl_path:
            dbg = Path(__file__).parent / f"debug_{category}_{seq:04d}.png"
            page.screenshot(path=str(dbg))
            log(f"    ❌  下载失败，截图: {dbg.name}", indent=3)
            return None

        if dl_path.suffix.lower() == ".zip":
            extracted = _extract_audio_from_zip(dl_path)
            if not extracted:
                log(f"    ⏭️  zip 内无音频，跳过: {dl_path.name}", indent=3)
                dl_path.unlink(missing_ok=True)
                return None
            dl_path = extracted
        elif dl_path.suffix.lower() not in AUDIO_EXTS:
            log(f"    ⏭️  非音频文件，跳过: {dl_path.name}", indent=3)
            dl_path.unlink(missing_ok=True)
            return None

        # ── Try to grab license PDF ───────────────────────────────────────────
        license_path = try_download_license_pdf(page, item_id, title, selectors)

        # ── Move audio to category folder ─────────────────────────────────────
        cat_d = get_category_dir(category, root)
        ext   = dl_path.suffix.lower() or ".mp3"
        dest  = cat_d / f"{category}_{seq:04d}_{safe_title[:45]}{ext}"
        shutil.move(str(dl_path), str(dest))
        log(f"    ✅  {dest.name}", indent=3)

        return {
            "download_date":    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "category":         category,
            "root":             root,
            "item_id":          item_id,
            "item_title":       title,
            "item_url":         item_url,
            "local_filename":   dest.name,
            "local_path":       str(dest),
            "license_file":     str(license_path) if license_path else "",
            "project_name":     project_name,
            "used_in_video":    "",
            "content_id_status": "pending",
            "notes":            "",
        }

    except Exception as e:
        log(f"    ❌  item error: {e}", indent=3)
        return None

# ── Search & collect URLs ──────────────────────────────────────────────────────
def collect_item_urls(page: Page, query: str, root: str,
                      sort: str, max_items: int, prefer_loop: bool,
                      selectors: dict | None = None,
                      debug: bool = False,
                      category: str | None = None) -> list[str]:
    selectors = selectors or {}
    full_query = _make_search_query(query, prefer_loop)

    urls:       list[str] = []
    seen_urls:  set[str]  = set()
    seen_ids:   set[str]  = set()
    page_num    = 1
    empty_runs  = 0
    max_pages   = 4

    while len(urls) < max_items and empty_runs < 2 and page_num <= max_pages:
        log(f"  🔍  p{page_num}: {full_query[:65]}", indent=2)
        found_on_page = 0

        search_urls = _build_search_urls(full_query, root, sort, page_num, selectors)
        for search_url in search_urls:
            if len(urls) >= max_items:
                break
            try:
                page.goto(search_url, wait_until="domcontentloaded", timeout=30_000)
                _wait_for_results(page)
                _scroll_results(page)
                raw = _evaluate_safe(page, EXTRACT_LINKS_JS)
            except Exception as e:
                log(f"    ⚠️  {search_url[:70]}… → {e}", indent=3)
                continue

            n = _merge_extracted(
                raw, urls, seen_urls, max_items, root,
                category=category, seen_ids=seen_ids,
            )
            if n:
                log(f"    ✓ elements search  +{n}", indent=3)
                found_on_page += n
                break

            if debug:
                dbg = Path(__file__).parent / f"debug_search_p{page_num}.png"
                page.screenshot(path=str(dbg), full_page=True)
                log(f"    debug screenshot: {dbg.name}", indent=3)

        log(f"    新增 {found_on_page}  累计 {len(urls)}/{max_items}", indent=3)
        empty_runs = 0 if found_on_page else empty_runs + 1
        page_num += 1
        time.sleep(1.0)

    return urls[:max_items]

def _merge_extracted(
    raw,
    urls: list[str],
    seen_urls: set[str],
    max_items: int,
    root: str,
    category: str | None = None,
    seen_ids: set[str] | None = None,
) -> int:
    seen_ids = seen_ids if seen_ids is not None else set()
    new_found = 0
    for item in (raw or []):
        href  = item.get("href", "")
        title = item.get("title", "")
        if not href:
            continue
        full = _normalize_item_url(href)
        if full in seen_urls:
            continue
        if not _url_allowed_for_root(full, root):
            continue
        iid = _extract_item_id(full)
        if iid in seen_ids or _item_already_acquired(iid, full):
            continue
        if title:
            ok = _category_fits(category, root, title) if category else _title_is_ok(title)
            if not ok:
                continue
        if "/search?" in full or full.endswith("/pricing") or full.endswith("/learn"):
            continue
        seen_urls.add(full)
        seen_ids.add(iid)
        urls.append(full)
        new_found += 1
        if len(urls) >= max_items:
            break
    return new_found

def _queue_curated_urls(cat: str, root: str, tier: str | None,
                        all_urls: list[str], seen_urls: set[str]) -> int:
    added = 0
    for pick in load_curated_picks(cat, tier):
        url = pick.get("url", "")
        if not url or not _url_allowed_for_root(url, root):
            continue
        iid = pick.get("item_id") or _extract_item_id(url)
        if _item_already_acquired(iid, url):
            continue
        if url in seen_urls:
            continue
        seen_urls.add(url)
        all_urls.append(url)
        added += 1
    return added


def _download_url_list(
    page: Page,
    urls: list[str],
    cat: str,
    root: str,
    project_name: str,
    selectors: dict | None,
    existing: int,
    needed: int,
    *,
    trust_curated: bool,
) -> int:
    saved = 0
    for url in urls:
        if saved >= needed:
            break
        iid = _extract_item_id(url)
        if _item_already_acquired(iid, url):
            log(f"  ⏭️  已在库: {url.split('/')[-1][:50]}", indent=1)
            continue
        seq = count_existing(cat, root) + 1
        slug = url.split("/")[-1][:60]
        log(f"  [{saved + 1}/{needed}] {slug} …", indent=1)
        row = download_item(
            page, url, cat, root, seq, project_name, selectors,
            trust_curated=trust_curated,
        )
        if row:
            _append_tracker(row)
            saved += 1
        time.sleep(2.5)
    return saved


# ── Category runner ────────────────────────────────────────────────────────────
def run_category(page: Page, entry: dict, project_name: str, limit: int | None,
                 selectors: dict | None = None, debug: bool = False,
                 use_curated: bool = False, curated_tier: str = "A",
                 *, curated_first: bool | None = None, search: bool = True):
    cat         = entry["category"]
    root        = entry.get("root", "sfx")
    label       = entry.get("label", cat)
    queries     = entry["queries"]
    target      = min(entry["target"], limit) if limit else entry["target"]
    sort        = entry.get("sort", "trending")
    prefer_loop = entry.get("prefer_loop", True)

    existing = count_existing(cat, root)
    if existing >= target:
        log(f"✅  [{cat}] 已有 {existing}/{target}，跳过。")
        return

    needed = target - existing
    log(f"\n{'═' * 58}")
    log(f"  [{cat}] {label}  →  目标 {target} | 当前 {existing} | 还需 {needed}")
    log(f"  project: {project_name}  root: envato_{root}/")
    if curated_first is None:
        curated_first = root == "music"
    log(f"{'═' * 58}")

    all_urls: list[str] = []
    seen_urls: set[str] = set()

    if curated_first or use_curated:
        tier = curated_tier if use_curated else None
        n_a = _queue_curated_urls(cat, root, tier, all_urls, seen_urls)
        log(f"  精选 URL（待下）: {n_a}")

    if search and not use_curated:
        per_query = min(12, max(8, needed + 3))
        stagnant = 0
        prev_len = len(all_urls)
        for q in queries:
            if len(all_urls) >= needed * 2:
                break
            if stagnant >= 2:
                log("  搜索无新结果，停止翻页/换词", indent=1)
                break
            found = collect_item_urls(
                page, q, root, sort, per_query, prefer_loop,
                selectors, debug, category=cat,
            )
            for u in found:
                if u not in seen_urls:
                    seen_urls.add(u)
                    all_urls.append(u)
            log(f"  累计 URL: {len(all_urls)}", indent=1)
            if len(all_urls) == prev_len:
                stagnant += 1
            else:
                stagnant = 0
                prev_len = len(all_urls)
            time.sleep(0.8)

    if not all_urls:
        log(f"  ⚠️  未找到可下载 URL，请用手动: envato_assist.py session --category {cat}")
        return

    log(f"\n  共 {len(all_urls)} 个候选 URL，开始下载（最多 {needed} 首）…")
    saved = _download_url_list(
        page, all_urls, cat, root, project_name, selectors,
        existing, needed, trust_curated=use_curated or curated_first,
    )

    final = count_existing(cat, root)
    log(f"\n✅  [{cat}] 完成  新下 {saved} 首 | 库内 {final}/{target}")

# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Envato Elements Audio Scraper")
    parser.add_argument("--category", default=None)
    parser.add_argument("--limit",    type=int, default=None)
    parser.add_argument("--inspect",  action="store_true")
    parser.add_argument("--debug-search", action="store_true",
                        help="Save screenshots when search returns 0 URLs")
    parser.add_argument("--curated", action="store_true",
                        help="Download from envato_curated_picks.json (recommended)")
    parser.add_argument("--tier", default="A", choices=["A", "B", "a", "b"],
                        help="Curated tier when using --curated")
    parser.add_argument("--batch", default=None,
                        help="Download a preset batch (e.g. sleep_batch_01)")
    parser.add_argument(
        "--sleep-music",
        action="store_true",
        help="One browser: sleep batches + curated + search for all sleep music categories",
    )
    args = parser.parse_args()

    ensure_dirs()
    selectors = load_selectors()

    raw_config  = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    project_cfg = raw_config.get("_project", {})
    project_name = project_cfg.get("name", "StateVerge NYC")
    config      = raw_config["categories"]

    if args.category:
        config = [e for e in config if e["category"] == args.category]
        if not config:
            cats = [e["category"] for e in raw_config["categories"]]
            print(f"❌  找不到 '{args.category}'，可用: {', '.join(cats)}")
            return

    with sync_playwright() as p:
        ctx = launch_browser(p)
        page = ctx.new_page()
        ensure_logged_in(page)

        if args.inspect:
            run_inspect(page, selectors)
            _pause_interactive("\n按 Enter 关闭浏览器 … ")
            ctx.close()
            return

        if args.batch:
            if args.category:
                log("⚠️  --batch 模式忽略 --category")
            run_batch(page, args.batch, project_name, selectors, limit=args.limit)
            _pause_interactive("\n按 Enter 关闭浏览器 … ")
            ctx.close()
            return

        if args.sleep_music:
            run_sleep_music_pack(
                page, project_name, selectors, raw_config["categories"], limit=args.limit,
            )
            log("\n" + "═" * 58)
            log("✅  Sleep music pack 完成")
            for cat in SLEEP_MUSIC_CATEGORIES:
                n = count_existing(cat, "music")
                log(f"   {cat:<22} {n:>3} 首", indent=1)
            log(f"\n   Tracker CSV: {TRACKER_CSV}")
            log("═" * 58)
            _pause_interactive("\n按 Enter 关闭浏览器 … ")
            ctx.close()
            return

        log(f"\n🎯  项目: {project_name}")
        log(f"📂  SFX  → {SFX_ROOT}")
        log(f"📂  Music → {MUSIC_ROOT}")
        log(f"📄  Tracker → {TRACKER_CSV}\n")

        log("📋  任务清单：")
        for e in config:
            ex = count_existing(e["category"], e.get("root", "sfx"))
            tg = min(e["target"], args.limit) if args.limit else e["target"]
            log(f"   {e['category']:<22} {ex:>3}/{tg:<4}  envato_{e.get('root','sfx')}/", indent=1)

        for entry in config:
            try:
                run_category(page, entry, project_name, limit=args.limit,
                             selectors=selectors, debug=args.debug_search,
                             use_curated=args.curated, curated_tier=args.tier)
            except Exception as e:
                log(f"❌  [{entry['category']}] 严重错误: {e}")

        log("\n" + "═" * 58)
        log("✅  全部完成！")
        for e in config:
            n = count_existing(e["category"], e.get("root", "sfx"))
            t = e["target"]
            bar = "█" * (n * 20 // max(t, 1)) + "░" * (20 - n * 20 // max(t, 1))
            log(f"   {e['category']:<22} [{bar}] {n:>3}/{t}", indent=1)
        log(f"\n   Tracker CSV: {TRACKER_CSV}")
        log("═" * 58)

        _pause_interactive("\n按 Enter 关闭浏览器 … ")
        ctx.close()

if __name__ == "__main__":
    main()
