#!/usr/bin/env python3
"""
Envato Assist — human-in-the-loop workflow (StateVerge NYC)

Envato / Cloudflare blocks reliable full automation. Use your normal browser
(logged into Elements), download manually, and let this script handle filing.

Workflow:
  1. open   — open search tabs for a category in your default browser
  2. session — open searches + watch inbox; you download, script files + CSV
  3. ingest — process files already in inbox
  4. log    — add one tracker row manually

Examples:
  python3 envato_assist.py open water_clean
  python3 envato_assist.py session --category water_clean
  python3 envato_assist.py ingest --category water_clean
  python3 envato_assist.py log --category water_clean --url 'https://...' --file /path/to/x.wav
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote_plus

# ── Paths (keep in sync with envato_scraper.py) ───────────────────────────────
INBOX_DIR    = Path("/Volumes/SV_CACHE/inbox/envato")
AUDIO_ROOT   = Path("/Volumes/SV_TRANSFER/04_AUDIO")
MUSIC_ROOT   = Path("/Volumes/SV_CACHE/04_AUDIO/envato_music")
SFX_ROOT     = AUDIO_ROOT / "envato_sfx"
LICENSES_DIR = AUDIO_ROOT / "envato_licenses"
LOGS_DIR     = AUDIO_ROOT / "envato_download_logs"
TRACKER_CSV  = LOGS_DIR / "envato_download_tracker.csv"
CONFIG_FILE  = Path(__file__).parent / "envato_config.json"
PICKS_FILE   = Path(__file__).parent / "envato_curated_picks.json"

ELEMENTS_SFX_SEARCH   = "https://elements.envato.com/sound-effects/search"
ELEMENTS_MUSIC_SEARCH = "https://elements.envato.com/audio/royalty-free-music/search"

AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".aac", ".aiff", ".aif"}
BAD_NAME_WORDS = {
    "hip", "swagger", "beats", "race", "underground", "sonata", "allegro",
    "mozart", "venezuela", "twilight", "stylish", "illadelph", "downtown",
    "vocal", "trap", "rap", "epic", "trailer", "logo", "sting",
}
CSV_FIELDS = [
    "download_date", "category", "root",
    "item_id", "item_title", "item_url",
    "local_filename", "local_path",
    "license_file", "project_name",
    "used_in_video", "content_id_status", "notes",
]


def log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def load_config() -> tuple[str, list[dict]]:
    raw = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    project = raw.get("_project", {}).get("name", "StateVerge NYC")
    return project, raw["categories"]


def find_category(name: str, categories: list[dict]) -> dict:
    for e in categories:
        if e["category"] == name:
            return e
    names = ", ".join(e["category"] for e in categories)
    print(f"❌  Unknown category '{name}'. Available: {names}")
    sys.exit(1)


def ensure_dirs():
    for d in (INBOX_DIR, MUSIC_ROOT, SFX_ROOT, LICENSES_DIR, LOGS_DIR):
        d.mkdir(parents=True, exist_ok=True)
    if not TRACKER_CSV.exists():
        with TRACKER_CSV.open("w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=CSV_FIELDS).writeheader()


def category_dir(category: str, root: str) -> Path:
    base = MUSIC_ROOT if root == "music" else SFX_ROOT
    d = base / category
    d.mkdir(parents=True, exist_ok=True)
    return d


def count_existing(category: str, root: str) -> int:
    d = category_dir(category, root)
    return sum(
        1 for f in d.iterdir()
        if f.is_file()
        and not f.name.startswith("._")
        and f.suffix.lower() in AUDIO_EXTS
    )


def _safe_filename(s: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", s).strip()[:70]


def _extract_item_id(url: str) -> str:
    slug = url.rstrip("/").split("/")[-1]
    if re.match(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", slug):
        return slug
    m = re.search(r"-([A-Z0-9]{6,8})$", slug)
    if m:
        return m.group(1)
    m = re.search(r"[A-Z0-9]{6,10}$", slug)
    return m.group(0) if m else slug[-12:]


def _title_from_url(url: str) -> str:
    slug = url.rstrip("/").split("/")[-1]
    slug = re.sub(r"-[A-Z0-9]{6,8}$", "", slug)
    return slug.replace("-", " ").strip() or slug


def append_tracker(row: dict):
    with TRACKER_CSV.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        w.writerow(row)


def search_urls(entry: dict, max_tabs: int = 4) -> list[str]:
    root = entry.get("root", "sfx")
    base = ELEMENTS_MUSIC_SEARCH if root == "music" else ELEMENTS_SFX_SEARCH
    urls = []
    for q in entry["queries"][:max_tabs]:
        urls.append(f"{base}?term={quote_plus(q)}")
    return urls


def open_urls(urls: list[str]):
    for url in urls:
        log(f"open → {url}")
        subprocess.run(["open", url], check=False)
        time.sleep(0.6)


def inbox_files() -> set[Path]:
    if not INBOX_DIR.exists():
        return set()
    return {
        p for p in INBOX_DIR.iterdir()
        if p.is_file()
        and p.suffix.lower() in AUDIO_EXTS
        and not p.name.startswith("._")
    }


def move_and_log(
    src: Path,
    category: str,
    root: str,
    project_name: str,
    item_url: str,
    item_title: str,
    license_file: str = "",
    notes: str = "",
) -> Path:
    seq = count_existing(category, root) + 1
    safe_title = _safe_filename(item_title or _title_from_url(item_url) or src.stem)
    ext = src.suffix.lower()
    dest = category_dir(category, root) / f"{category}_{seq:04d}_{safe_title[:45]}{ext}"
    shutil.move(str(src), str(dest))
    row = {
        "download_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "category": category,
        "root": root,
        "item_id": _extract_item_id(item_url) if item_url else "",
        "item_title": item_title or safe_title,
        "item_url": item_url,
        "local_filename": dest.name,
        "local_path": str(dest),
        "license_file": license_file,
        "project_name": project_name,
        "used_in_video": "",
        "content_id_status": "pending",
        "notes": notes,
    }
    append_tracker(row)
    return dest


def prompt_line(label: str, default: str = "") -> str:
    hint = f" [{default}]" if default else ""
    val = input(f"{label}{hint}: ").strip()
    return val or default


def cmd_open(category: str, max_tabs: int):
    ensure_dirs()
    project, categories = load_config()
    entry = find_category(category, categories)
    urls = search_urls(entry, max_tabs=max_tabs)
    log(f"项目: {project}  |  {entry['label']}  |  已有 {count_existing(category, entry.get('root','sfx'))}/{entry['target']}")
    log("在浏览器里手动 Download → 选项目 StateVerge NYC → 保存 license PDF 到 envato_licenses/")
    log(f"下载文件会进: {INBOX_DIR}")
    open_urls(urls)
    log("搜索页已打开。下载完成后运行:")
    log(f"  python3 envato_assist.py ingest --category {category}")


def cmd_ingest(category: str, auto_url: str | None):
    ensure_dirs()
    project, categories = load_config()
    entry = find_category(category, categories)
    root = entry.get("root", "sfx")
    files = sorted(inbox_files())
    if not files:
        log(f"inbox 为空: {INBOX_DIR}")
        return

    log(f"处理 {len(files)} 个 inbox 文件 → {category}")
    for src in files:
        log(f"\n文件: {src.name}")
        url = auto_url or prompt_line("Envato item URL (回车跳过)", "")
        if not url:
            log("  跳过（未填 URL）")
            continue
        title = prompt_line("Item title (可回车自动)", _title_from_url(url))
        lic = prompt_line("License PDF 路径 (可回车)", "")
        dest = move_and_log(src, category, root, project, url, title, lic)
        log(f"  ✅  {dest.name}")


def cmd_session(category: str, max_tabs: int):
    ensure_dirs()
    project, categories = load_config()
    entry = find_category(category, categories)
    root = entry.get("root", "sfx")
    target = entry["target"]
    seen = inbox_files()

    log(f"Session: {entry['label']}  ({count_existing(category, root)}/{target})")
    log("1) 浏览器手动下载  2) 终端回车登记  3) 输入 q 退出")
    open_urls(search_urls(entry, max_tabs=max_tabs))

    while count_existing(category, root) < target:
        cur = inbox_files()
        new_files = sorted(cur - seen)
        if new_files:
            for src in new_files:
                log(f"\n📥 新文件: {src.name}")
                url = prompt_line("粘贴 Envato item URL")
                if not url:
                    log("  留在 inbox，下次再登记")
                    continue
                title = prompt_line("Title", _title_from_url(url))
                lic = prompt_line("License PDF path", "")
                dest = move_and_log(src, category, root, project, url, title, lic)
                log(f"  ✅  {dest.name}  ({count_existing(category, root)}/{target})")
                seen.add(src)
            seen = inbox_files()
            continue

        cmd = input("\n[Enter=刷新  q=退出  o=重开搜索页]: ").strip().lower()
        if cmd == "q":
            break
        if cmd == "o":
            open_urls(search_urls(entry, max_tabs=max_tabs))
        time.sleep(0.5)

    log(f"完成 session: {count_existing(category, root)}/{target}")


def cmd_log(category: str, url: str, file_path: str, title: str, license_file: str):
    ensure_dirs()
    project, categories = load_config()
    entry = find_category(category, categories)
    root = entry.get("root", "sfx")
    src = Path(file_path).expanduser()
    if not src.exists():
        print(f"❌  File not found: {src}")
        sys.exit(1)
    if src.parent.resolve() == INBOX_DIR.resolve() or src.parent.resolve() != category_dir(category, root).resolve():
        dest = move_and_log(src, category, root, project, url, title, license_file)
    else:
        dest = src
        append_tracker({
            "download_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "category": category,
            "root": root,
            "item_id": _extract_item_id(url),
            "item_title": title or _title_from_url(url),
            "item_url": url,
            "local_filename": dest.name,
            "local_path": str(dest),
            "license_file": license_file,
            "project_name": project,
            "used_in_video": "",
            "content_id_status": "pending",
            "notes": "",
        })
    log(f"✅  logged: {dest.name}")


def load_picks() -> list[dict]:
    if not PICKS_FILE.exists():
        print(f"❌  Missing {PICKS_FILE}")
        sys.exit(1)
    data = json.loads(PICKS_FILE.read_text(encoding="utf-8"))
    return data.get("picks", [])


def cmd_picks(category: str | None, tier: str | None, open_browser: bool):
    picks = load_picks()
    if category:
        picks = [p for p in picks if p.get("category") == category]
    if tier:
        picks = [p for p in picks if p.get("tier", "").upper() == tier.upper()]

    if not picks:
        print("（无匹配精选）")
        return

    print(f"\n{'Tier':<5} {'Category':<18} {'ID':<10} {'Title':<36} URL")
    print("─" * 110)
    urls: list[str] = []
    for p in picks:
        print(
            f"{p.get('tier','?'):<5} {p.get('category',''):<18} "
            f"{p.get('item_id',''):<10} {(p.get('title') or '')[:34]:<36} {p.get('url','')}"
        )
        if p.get("url"):
            urls.append(p["url"])

    print(f"\n共 {len(picks)} 首精选")
    print("下载前试听：无 vocal / 无 thunder / 无 sudden hit")
    print("下载后：项目 StateVerge NYC + 保存 license PDF\n")

    if open_browser:
        log(f"打开 {len(urls)} 个精选页 …")
        open_urls(urls[:12])
        if len(urls) > 12:
            log(f"（仅打开前 12 个，其余见上方列表）")


def cmd_cleanup(category: str, apply: bool):
    _, categories = load_config()
    entry = find_category(category, categories)
    root = entry.get("root", "sfx")
    folder = category_dir(category, root)
    bad: list[Path] = []
    for f in folder.iterdir():
        if not f.is_file() or f.name.startswith("._"):
            continue
        name = f.stem.lower()
        if f.suffix.lower() == ".zip":
            bad.append(f)
            continue
        if any(w in name for w in BAD_NAME_WORDS):
            bad.append(f)
        elif root == "sfx" and category == "water_clean":
            if not any(x in name for x in ("water", "rain", "stream", "flow", "ambien", "lake", "river")):
                bad.append(f)
    if not bad:
        log(f"✅  {folder} 无疑似错误文件")
        return
    log(f"疑似错误文件 {len(bad)} 个:")
    for f in bad:
        log(f"  {f.name}")
    if not apply:
        log("dry-run。确认删除: python3 envato_assist.py cleanup --category {0} --apply".format(category))
        return
    for f in bad:
        f.unlink(missing_ok=True)
    log(f"✅  已删除 {len(bad)} 个文件")


def cmd_links(category: str | None):
    _, categories = load_config()
    if category:
        categories = [find_category(category, categories)]
    for entry in categories:
        root = entry.get("root", "sfx")
        n = count_existing(entry["category"], root)
        print(f"\n## {entry['category']} — {entry['label']} ({n}/{entry['target']})")
        for url in search_urls(entry, max_tabs=len(entry["queries"])):
            print(url)


def main():
    parser = argparse.ArgumentParser(
        description="Envato manual-download assist (anti-bot safe workflow)",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_open = sub.add_parser("open", help="Open search tabs in default browser")
    p_open.add_argument("category")
    p_open.add_argument("--tabs", type=int, default=4, help="Max search tabs (default 4)")

    p_sess = sub.add_parser("session", help="Open searches + interactive inbox watch")
    p_sess.add_argument("--category", required=True)
    p_sess.add_argument("--tabs", type=int, default=4)

    p_ingest = sub.add_parser("ingest", help="File inbox downloads into library + CSV")
    p_ingest.add_argument("--category", required=True)
    p_ingest.add_argument("--url", default=None, help="Same URL for every file in batch")

    p_log = sub.add_parser("log", help="Log one item to CSV (optional move from inbox)")
    p_log.add_argument("--category", required=True)
    p_log.add_argument("--url", required=True)
    p_log.add_argument("--file", required=True)
    p_log.add_argument("--title", default="")
    p_log.add_argument("--license", default="")

    p_links = sub.add_parser("links", help="Print search URLs")
    p_links.add_argument("category", nargs="?", default=None)

    p_picks = sub.add_parser("picks", help="Show curated sleep/spa picks")
    p_picks.add_argument("--category", default=None)
    p_picks.add_argument("--tier", default=None, choices=["A", "B", "a", "b"])
    p_picks.add_argument("--open", action="store_true", help="Open pick URLs in browser")

    p_cleanup = sub.add_parser("cleanup", help="Remove wrong downloads (hip hop zips etc.)")
    p_cleanup.add_argument("--category", required=True)
    p_cleanup.add_argument("--apply", action="store_true", help="Actually delete files")

    args = parser.parse_args()
    if args.cmd == "open":
        cmd_open(args.category, args.tabs)
    elif args.cmd == "session":
        cmd_session(args.category, args.tabs)
    elif args.cmd == "ingest":
        cmd_ingest(args.category, args.url)
    elif args.cmd == "log":
        cmd_log(args.category, args.url, args.file, args.title, args.license)
    elif args.cmd == "links":
        cmd_links(args.category)
    elif args.cmd == "picks":
        cmd_picks(args.category, args.tier, args.open)
    elif args.cmd == "cleanup":
        cmd_cleanup(args.category, args.apply)


if __name__ == "__main__":
    main()
