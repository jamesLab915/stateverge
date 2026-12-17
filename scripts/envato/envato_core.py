#!/usr/bin/env python3
"""Shared paths, tracker, and dedup for Envato download tools."""
from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROFILE_DIR = Path.home() / "StateVerge" / "data" / "envato_browser_profile"
INBOX_DIR = Path("/Volumes/SV_CACHE/inbox/envato")
# Music migrated to SV_CACHE; SFX / licenses / download logs stay on SV_TRANSFER.
AUDIO_ROOT = Path("/Volumes/SV_TRANSFER/04_AUDIO")
MUSIC_ROOT = Path("/Volumes/SV_CACHE/04_AUDIO/envato_music")
SFX_ROOT = AUDIO_ROOT / "envato_sfx"
LICENSES_DIR = AUDIO_ROOT / "envato_licenses"
LOGS_DIR = AUDIO_ROOT / "envato_download_logs"
TRACKER_CSV = LOGS_DIR / "envato_download_tracker.csv"
CONFIG_FILE = Path(__file__).parent / "envato_config.json"
SELECTORS_FILE = Path(__file__).parent / "envato_selectors.json"
MANIFEST_DIR = Path(__file__).parent / "manifests"

AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".aac", ".aiff", ".aif"}
ELEMENTS_ITEM_RE = re.compile(
    r"^https://elements\.envato\.com/[a-z0-9][a-z0-9-]*-[A-Z0-9]{6,8}$"
)

SLEEP_MUSIC_CATEGORIES = (
    "ambient_pad_drone",
    "sleep_spa",
    "meditation_zen",
    "soft_piano",
    "soft_guitar",
)

CSV_FIELDS = [
    "download_date", "category", "root",
    "item_id", "item_title", "item_url",
    "local_filename", "local_path",
    "license_file", "project_name",
    "used_in_video", "content_id_status", "notes",
]


def log(msg: str, indent: int = 0) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {'  ' * indent}{msg}", flush=True)


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ensure_dirs() -> None:
    for d in (PROFILE_DIR, INBOX_DIR, MUSIC_ROOT, SFX_ROOT, LICENSES_DIR, LOGS_DIR, MANIFEST_DIR):
        d.mkdir(parents=True, exist_ok=True)
    if not TRACKER_CSV.exists():
        with TRACKER_CSV.open("w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=CSV_FIELDS).writeheader()


def load_config() -> tuple[str, list[dict[str, Any]]]:
    raw = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    project = raw.get("_project", {}).get("name", "StateVerge NYC")
    return project, raw["categories"]


def load_selectors() -> dict[str, Any]:
    if not SELECTORS_FILE.exists():
        return {}
    try:
        return json.loads(SELECTORS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def category_dir(category: str, root: str) -> Path:
    base = MUSIC_ROOT if root == "music" else SFX_ROOT
    d = base / category
    d.mkdir(parents=True, exist_ok=True)
    return d


def count_category_files(category: str, root: str) -> int:
    d = category_dir(category, root)
    return sum(
        1 for f in d.iterdir()
        if f.is_file() and not f.name.startswith("._") and f.suffix.lower() in AUDIO_EXTS
    )


def _safe_filename(s: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", s).strip()[:70]


def extract_item_id(url: str) -> str:
    slug = url.rstrip("/").split("/")[-1]
    if re.match(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", slug):
        return slug
    m = re.search(r"-([A-Z0-9]{6,8})$", slug)
    if m:
        return m.group(1)
    m = re.search(r"[A-Z0-9]{6,10}$", slug)
    return m.group(0) if m else slug[-12:]


def normalize_elements_url(url: str) -> str:
    u = url.strip().split("?")[0].rstrip("/")
    if not u.startswith("http"):
        u = f"https://elements.envato.com/{u.lstrip('/')}"
    return u


def is_elements_item_url(url: str) -> bool:
    return bool(ELEMENTS_ITEM_RE.match(normalize_elements_url(url)))


def tracker_rows() -> list[dict[str, str]]:
    if not TRACKER_CSV.exists():
        return []
    with TRACKER_CSV.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def acquired_item_ids() -> set[str]:
    ids: set[str] = set()
    for row in tracker_rows():
        iid = (row.get("item_id") or "").strip()
        if iid:
            ids.add(iid.upper())
    return ids


def item_already_acquired(item_id: str, item_url: str = "") -> bool:
    iid = item_id.upper()
    for row in tracker_rows():
        if (row.get("item_id") or "").upper() == iid:
            return True
        if item_url and row.get("item_url", "").rstrip("/") == item_url.rstrip("/"):
            return True
    return False


def append_tracker(row: dict[str, Any]) -> None:
    with TRACKER_CSV.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        w.writerow(row)


def next_seq_filename(category: str, root: str, title: str, ext: str) -> Path:
    seq = count_category_files(category, root) + 1
    safe = _safe_filename(title)[:45]
    return category_dir(category, root) / f"{category}_{seq:04d}_{safe}{ext}"
