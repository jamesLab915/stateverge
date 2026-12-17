#!/usr/bin/env python3
"""
Consolidate ALL Suno music from every drive into SV_CACHE/04_AUDIO/music/stateverge_suno/
with a clean folder structure. Deduplicates by MD5 hash.

Source locations:
  SV_CACHE/inbox/suno/              → holiday + _remaining (deep focus)
  SV_BACKUP/suno/                   → vocal albums, ambient, worship, etc.
  SV_CACHE/04_AUDIO/music/stateverge_suno/  (existing, keep in place)

Target structure:
  SV_CACHE/04_AUDIO/music/stateverge_suno/
    01_holiday/
      christmas/orchestral/
      christmas/gospel_pop/
      christmas/solo_piano_ambient/
      thanksgiving/...
      new_year/...
      halloween/...
      easter/...
    02_ambient_deep_focus/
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
    03_vocal_albums/
    04_worship/
    05_cinematic/
    06_overnight_ambient/
    07_public_domain/
    08_neo_soul_rnb/
    09_misc/
"""
from __future__ import annotations
import hashlib, re, shutil, sys
from pathlib import Path
from datetime import datetime

TRANSFER    = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
CACHE_SUNO  = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
BACKUP_SUNO = Path("/Volumes/SV_BACKUP/suno")
AUDIO_EXTS  = {".mp3", ".wav", ".m4a", ".flac", ".aac"}

def log(msg): print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

def is_audio(p: Path) -> bool:
    return p.is_file() and p.suffix.lower() in AUDIO_EXTS and not p.name.startswith("._")

def file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        while chunk := f.read(131072):
            h.update(chunk)
    return h.hexdigest()

def safe_dest(dest: Path) -> Path:
    if not dest.exists():
        return dest
    stem, suf = dest.stem, dest.suffix
    i = 1
    while True:
        d = dest.parent / f"{stem}_{i:02d}{suf}"
        if not d.exists():
            return d
        i += 1

def move_file(src: Path, dest_dir: Path) -> Path | None:
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = safe_dest(dest_dir / src.name)
    try:
        shutil.move(str(src), str(dest))
        return dest
    except Exception as e:
        log(f"  MOVE ERROR {src.name}: {e}")
        return None

# ── Mapping rules for SV_BACKUP ──────────────────────────────────────────────

def map_backup(src: Path) -> Path:
    """Map SV_BACKUP/suno/... → target folder in TRANSFER."""
    parts = src.relative_to(BACKUP_SUNO).parts
    top = parts[0] if parts else ""

    if "vocal_albums" in top or "vocal_v2" in top or "sia_extra" in top:
        return TRANSFER / "03_vocal_albums" / Path(*parts)
    if "overnight_ambient" in top:
        return TRANSFER / "06_overnight_ambient" / Path(*parts[1:])
    if "public_domain" in top:
        return TRANSFER / "07_public_domain" / Path(*parts[1:])
    if "neo_soul" in top or "rnb" in top.lower():
        return TRANSFER / "08_neo_soul_rnb" / Path(*parts)
    if "worship" in top or "faith" in top:
        return TRANSFER / "04_worship" / Path(*parts)
    if "music_v3_zh" in top:
        return TRANSFER / "05_cinematic" / "v3_zh" / Path(*parts[1:])
    return TRANSFER / "09_misc" / Path(*parts)

def map_existing_transfer(src: Path) -> Path:
    """Map existing SV_TRANSFER/stateverge_suno/... → keep or re-bucket."""
    rel = src.relative_to(TRANSFER)
    parts = rel.parts
    top = parts[0] if parts else ""

    if top in ("sleep", "sleep_felt", "spa", "skyline_ambient", "west_coast_drive"):
        return TRANSFER / "02_ambient_deep_focus" / "01_ambient_atmospheric" / src.name
    if "worship" in top or "hymn" in top:
        return TRANSFER / "04_worship" / src.name
    if "rnb" in top or "neo_soul" in top:
        return TRANSFER / "08_neo_soul_rnb" / src.name
    if "sia" in top:
        return TRANSFER / "03_vocal_albums" / top / src.name
    if top in ("01_holiday", "02_ambient_deep_focus", "03_vocal_albums",
               "04_worship", "05_cinematic", "06_overnight_ambient",
               "07_public_domain", "08_neo_soul_rnb", "09_misc"):
        return src  # already in right place
    return TRANSFER / "09_misc" / src.name


def main():
    log("=== Suno Consolidation to SV_TRANSFER ===\n")

    # ── Step 1: Move holiday albums from SV_CACHE ─────────────────────────────
    log("── Step 1: Holiday albums (SV_CACHE → SV_TRANSFER/01_holiday/) ──")
    holiday_dirs = [d for d in CACHE_SUNO.iterdir()
                    if d.is_dir() and d.name not in ("_remaining", "_misc", "sv_hope_test")]
    moved_holiday = 0
    for h_dir in sorted(holiday_dirs):
        dest_base = TRANSFER / "01_holiday" / h_dir.name
        for f in sorted(h_dir.rglob("*")):
            if is_audio(f):
                rel = f.relative_to(h_dir)
                dest = safe_dest(dest_base / rel)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(f), str(dest))
                moved_holiday += 1
    log(f"  Moved {moved_holiday} holiday songs\n")

    # ── Step 2: Move _remaining deep-focus from SV_CACHE ─────────────────────
    log("── Step 2: Deep focus (_remaining → SV_TRANSFER/02_ambient_deep_focus/) ──")
    remaining = CACHE_SUNO / "_remaining"
    moved_df = 0
    if remaining.exists():
        for f in sorted(remaining.rglob("*")):
            if is_audio(f):
                rel = f.relative_to(remaining)
                dest = safe_dest(TRANSFER / "02_ambient_deep_focus" / rel)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(f), str(dest))
                moved_df += 1
    log(f"  Moved {moved_df} deep-focus songs\n")

    # ── Step 3: Move _misc from SV_CACHE ─────────────────────────────────────
    log("── Step 3: Misc (SV_CACHE/_misc → SV_TRANSFER/09_misc/) ──")
    misc_src = CACHE_SUNO / "_misc"
    moved_misc = 0
    if misc_src.exists():
        for f in sorted(misc_src.glob("*.mp3")):
            if is_audio(f):
                dest = move_file(f, TRANSFER / "09_misc")
                if dest:
                    moved_misc += 1
    log(f"  Moved {moved_misc} misc songs\n")

    # ── Step 4: Move SV_BACKUP ────────────────────────────────────────────────
    log("── Step 4: SV_BACKUP/suno → SV_TRANSFER ──")
    moved_backup = 0
    if BACKUP_SUNO.exists():
        for f in sorted(BACKUP_SUNO.rglob("*")):
            if is_audio(f):
                dest_dir = map_backup(f).parent
                dest = safe_dest(dest_dir / f.name)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(f), str(dest))
                moved_backup += 1
                if moved_backup % 200 == 0:
                    log(f"  {moved_backup} moved…")
    log(f"  Moved {moved_backup} songs from SV_BACKUP\n")

    # ── Step 5: Re-bucket existing SV_TRANSFER files ─────────────────────────
    log("── Step 5: Re-bucket existing SV_TRANSFER top-level folders ──")
    skip_tops = {"01_holiday","02_ambient_deep_focus","03_vocal_albums",
                 "04_worship","05_cinematic","06_overnight_ambient",
                 "07_public_domain","08_neo_soul_rnb","09_misc"}
    moved_rebucket = 0
    for item in sorted(TRANSFER.iterdir()):
        if item.is_dir() and item.name not in skip_tops:
            for f in sorted(item.rglob("*")):
                if is_audio(f):
                    new_dest = map_existing_transfer(f)
                    if new_dest != f:
                        new_dest.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(f), str(safe_dest(new_dest)))
                        moved_rebucket += 1
            # remove empty dirs
            try:
                shutil.rmtree(str(item), ignore_errors=False)
            except Exception:
                pass
    log(f"  Re-bucketed {moved_rebucket} songs\n")

    # ── Step 6: Global MD5 dedup ──────────────────────────────────────────────
    log("── Step 6: Global MD5 deduplication ──")
    seen: dict[str, Path] = {}
    dupes = 0
    all_files = sorted(TRANSFER.rglob("*"))
    total_files = sum(1 for f in all_files if is_audio(f))
    log(f"  Scanning {total_files} audio files…")
    checked = 0
    for f in sorted(TRANSFER.rglob("*")):
        if not is_audio(f):
            continue
        h = file_md5(f)
        checked += 1
        if checked % 500 == 0:
            log(f"  {checked}/{total_files} scanned, {dupes} dupes removed…")
        if h in seen:
            f.unlink()
            dupes += 1
        else:
            seen[h] = f
    log(f"  Removed {dupes} exact duplicates\n")

    # ── Step 7: Final count ───────────────────────────────────────────────────
    log("── Final structure ──")
    grand = 0
    for d in sorted(TRANSFER.iterdir()):
        if d.is_dir():
            n = sum(1 for f in d.rglob("*") if is_audio(f))
            if n:
                log(f"  {d.name}: {n} songs")
                grand += n
    log(f"\n  GRAND TOTAL: {grand} songs in SV_TRANSFER")
    log(f"  Path: {TRANSFER}")

if __name__ == "__main__":
    main()
