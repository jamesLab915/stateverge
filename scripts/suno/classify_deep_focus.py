#!/usr/bin/env python3
"""
Fetch all Suno clips, classify by mood/style for deep-focus MV use,
and move files from _remaining/ into named subfolders.

Output structure:
  _remaining/
    01_ambient_atmospheric/
    02_cinematic_orchestral/
    03_piano_meditative/
    04_lo_fi_chill/
    05_electronic_atmospheric/
    06_nature_soundscape/
    07_worship_spiritual/
    08_jazz_lounge/
    09_vocal_pop/
    00_other/
"""
from __future__ import annotations
import json, re, sys, time
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parent))
from playwright.sync_api import sync_playwright
from suno_api_client import SunoApiClient

INBOX       = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
REMAINING   = INBOX / "_remaining"
PROFILE_DIR = Path.home() / "StateVerge" / "data" / "suno_browser_profile"

# Priority order matters — first match wins
CATEGORIES: list[tuple[str, str, list[str]]] = [
    ("01_ambient_atmospheric", "Ambient / Atmospheric", [
        "ambient", "atmospheric", "soundscape", "ethereal", "textural",
        "airy", "drifting", "floating", "immersive", "expansive", "space",
        "cinematic ambient", "dark ambient", "soft ambient",
    ]),
    ("02_cinematic_orchestral", "Cinematic / Orchestral", [
        "orchestral", "cinematic", "epic", "symphonic", "strings",
        "film score", "score", "dramatic", "sweeping", "majestic",
        "chamber", "brass", "choir", "choral", "orchestration",
    ]),
    ("03_piano_meditative", "Piano / Meditative", [
        "solo piano", "piano", "meditative", "meditation", "mindful",
        "contemplative", "introspective", "quiet", "peaceful", "serene",
        "sparse piano", "intimate piano", "broken piano",
    ]),
    ("04_lo_fi_chill", "Lo-Fi / Chill", [
        "lo-fi", "lo fi", "lofi", "chillwave", "chill", "downtempo",
        "bedroom pop", "tape", "vinyl", "dusty", "grainy", "mellow",
        "lazy", "hazy", "dreamy", "vibe",
    ]),
    ("05_electronic_atmospheric", "Electronic / Atmospheric", [
        "electronic", "synth", "synthesizer", "pad", "drone", "modular",
        "electronica", "idm", "glitch", "pulse", "arpeggio",
        "digital", "minimal electronic", "post-rock electronic",
    ]),
    ("06_nature_soundscape", "Nature / Soundscape", [
        "nature", "rain", "ocean", "forest", "wind", "water",
        "binaural", "field recording", "sound bath", "singing bowl",
        "himalayan", "tibetan", "zen",
    ]),
    ("07_worship_spiritual", "Worship / Spiritual", [
        "worship", "gospel", "sacred", "hymn", "devotional",
        "spiritual", "prayer", "blessing", "faith", "holy",
        "church", "praise", "christian",
    ]),
    ("08_jazz_lounge", "Jazz / Lounge", [
        "jazz", "lounge", "bossa nova", "blues", "swing",
        "late night jazz", "smooth jazz", "neo soul", "r&b", "rb soul",
        "soul", "funk", "groove",
    ]),
    ("09_vocal_pop", "Vocal / Pop", [
        "vocal", "pop", "singer", "ballad", "indie",
        "folk", "acoustic", "country", "singer-songwriter",
    ]),
]
OTHER_DIR = "00_other"


def log(msg): print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

def sanitize(name): return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip()[:80]

def get_tags(clip: dict) -> str:
    tags = (clip.get("metadata", {}) or {}).get("tags", "") or clip.get("tags", "") or ""
    title = clip.get("title", "") or ""
    return (tags + " " + title).lower()

def classify(clip: dict) -> str:
    hay = get_tags(clip)
    for folder, _, keywords in CATEGORIES:
        if any(kw in hay for kw in keywords):
            return folder
    return OTHER_DIR


def build_title_index(folder: Path) -> dict[str, Path]:
    """Map normalized title → file path for all mp3s in folder (non-recursive)."""
    idx: dict[str, Path] = {}
    for f in folder.glob("*.mp3"):
        stem = re.sub(r"^\d{4}_", "", f.stem)  # strip leading NNNN_
        idx[stem.lower()] = f
        # Also index without extra suffixes like _1, _2
        base = re.sub(r"_\d+$", "", stem).lower()
        idx.setdefault(base, f)
    return idx


def main():
    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        (PROFILE_DIR / name).unlink(missing_ok=True)

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR), headless=False,
            viewport={"width": 1280, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = ctx.new_page()
        log("Connecting to Suno…")
        client = SunoApiClient(page, ctx.request)
        client.bootstrap()

        log("Fetching all clips (1-2 min)…")
        clips = client.fetch_all_clips(page_size=50)
        log(f"Total clips: {len(clips)}")
        ctx.close()

    # Save metadata for reference
    meta_path = REMAINING / "_clip_metadata.json"
    with open(meta_path, "w") as f:
        json.dump(clips, f, indent=2, default=str)
    log(f"Metadata saved → {meta_path.name}")

    # Count classification
    cat_counts: dict[str, int] = {}
    for clip in clips:
        cat = classify(clip)
        cat_counts[cat] = cat_counts.get(cat, 0) + 1

    log("\n=== Classification preview ===")
    for folder, label, _ in CATEGORIES:
        n = cat_counts.get(folder, 0)
        log(f"  {folder}  {label}: {n}")
    log(f"  {OTHER_DIR}  Other: {cat_counts.get(OTHER_DIR, 0)}")
    log(f"  Total: {sum(cat_counts.values())}")

    # Create output folders
    for folder, _, _ in CATEGORIES:
        (REMAINING / folder).mkdir(exist_ok=True)
    (REMAINING / OTHER_DIR).mkdir(exist_ok=True)

    # Build index of files in _remaining root
    log("\n=== Moving files into category folders ===")
    title_idx = build_title_index(REMAINING)

    moved = 0
    not_found = 0

    for clip in clips:
        cat = classify(clip)
        title = sanitize(clip.get("title", "") or "unknown")
        dest_dir = REMAINING / cat

        # Try to find the file
        src = title_idx.get(title.lower())
        if src is None:
            src = title_idx.get(re.sub(r"_\d+$", "", title).lower())

        if src and src.exists() and src.parent == REMAINING:
            dest = dest_dir / src.name
            if dest.exists():
                # rename with suffix to avoid collision
                dest = dest_dir / f"{src.stem}_{int(time.time() % 10000)}{src.suffix}"
            src.rename(dest)
            moved += 1
        else:
            not_found += 1

    log(f"  Moved: {moved}  Not matched: {not_found}")

    # Final count per folder
    log("\n=== Final count ===")
    grand = 0
    for folder, label, _ in CATEGORIES:
        d = REMAINING / folder
        n = len(list(d.glob("*.mp3")))
        if n:
            log(f"  {folder}  ({label}): {n} songs")
            grand += n
    n_other = len(list((REMAINING / OTHER_DIR).glob("*.mp3")))
    if n_other:
        log(f"  {OTHER_DIR}  (Other): {n_other} songs")
        grand += n_other
    # remaining root (unmatched)
    n_root = len(list(REMAINING.glob("*.mp3")))
    log(f"  (unmatched in root): {n_root} songs")
    log(f"\n  TOTAL organized: {grand}  |  unmatched: {n_root}")


if __name__ == "__main__":
    main()
