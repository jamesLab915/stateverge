#!/usr/bin/env python3
"""Align holiday inbox MP3s to manifest titles (one canonical filename per song).

Renames audio to ``{song_slug}.mp3`` from ``<variant>.suno.json``, matching Suno
clips by title and local file MD5. Re-register catalog afterward.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts/suno"))

from playwright.sync_api import sync_playwright

from agents.holiday_albums.spec import load_config
from suno_api_client import SunoApiClient
from suno_dedup import file_md5
from suno_title_match import titles_match
from suno_workspace import dismiss_restore_dialog

PROFILE_DIR = REPO / "data/suno_browser_profile"
INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
DATA = REPO / "data/holiday_albums"
FFPROBE = shutil.which("ffprobe") or "/opt/homebrew/bin/ffprobe"


def _log(msg: str) -> None:
    print(msg, flush=True)


def _probe_duration(path: Path) -> float:
    try:
        r = subprocess.run(
            [
                FFPROBE,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        return max(0.0, float((r.stdout or "0").strip().splitlines()[0]))
    except (ValueError, IndexError):
        return 0.0


def _download_url(url: str, dest: Path) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=120) as resp:
            data = resp.read()
        if len(data) < 1000:
            return False
        dest.write_bytes(data)
        return True
    except Exception:
        return False


def _find_clip(clips: list[dict], title: str, used: set[str]) -> dict | None:
    ranked: list[tuple[float, dict]] = []
    for clip in clips:
        cid = str(clip.get("id") or "")
        if not cid or cid in used:
            continue
        if (clip.get("status") or "") not in ("complete", "streaming"):
            continue
        ct = str(clip.get("title") or "")
        if not ct:
            continue
        score = 0.0
        if titles_match(title, ct):
            score += 5.0
        if ct.lower().strip() == title.lower().strip():
            score += 4.0
        # token overlap fallback
        tw = {w for w in title.lower().split() if len(w) > 3}
        cw = {w for w in ct.lower().split() if len(w) > 3}
        if tw and cw:
            overlap = len(tw & cw) / max(len(tw), len(cw))
            score += overlap * 4.0
        if score >= 3.0:
            ranked.append((score, clip))
    if not ranked:
        return None
    ranked.sort(key=lambda x: x[0], reverse=True)
    return ranked[0][1]


def _legacy_index(path: Path) -> int:
    m = re.search(r"_(\d{3})\.", path.name)
    if m:
        return int(m.group(1))
    m = re.search(r"_(\d{2})_", path.name)
    return int(m.group(1)) if m else 9999


def align_variant(
    slug: str,
    clips: list[dict] | None,
    *,
    dry_run: bool = False,
    local_only: bool = False,
) -> dict:
    cfg = load_config()
    variant = next((v for v in cfg.all_variants() if v.slug == slug), None)
    if variant is None:
        raise KeyError(f"unknown variant slug: {slug}")

    meta_path = DATA / variant.holiday_key / f"{slug}.suno.json"
    if not meta_path.is_file():
        raise FileNotFoundError(meta_path)
    songs = json.loads(meta_path.read_text(encoding="utf-8")).get("songs") or []
    songs = sorted(songs, key=lambda s: int(s.get("track_no") or 0))

    cat_dir = INBOX / slug
    if not cat_dir.is_dir():
        raise FileNotFoundError(cat_dir)

    slug_pattern = re.compile(rf"^{re.escape(slug)}_\d{{2}}_.+\.mp3$", re.IGNORECASE)
    already = sum(1 for p in cat_dir.glob("*.mp3") if slug_pattern.match(p.name))
    if already >= len(songs):
        _log(f"  skip ({already} slug-named tracks already)")
        report: dict = {"slug": slug, "skipped": True, "aligned": [], "missing": [], "orphans": [], "fallback": []}
        return report

    lock_path = cat_dir / ".align.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    lock_fh = lock_path.open("w")
    try:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        _log("  skip (another align in progress)")
        lock_fh.close()
        return {"slug": slug, "skipped": True, "reason": "locked"}

    report: dict = {"slug": slug, "aligned": [], "missing": [], "orphans": [], "fallback": []}
    locals_by_md5: dict[str, Path] = {}
    for mp3 in cat_dir.glob("*.mp3"):
        if mp3.name.startswith("._"):
            continue
        try:
            locals_by_md5[file_md5(mp3)] = mp3
        except OSError:
            continue
    orphan_dir = cat_dir / "_orphan"
    if orphan_dir.is_dir():
        for mp3 in orphan_dir.glob("*.mp3"):
            if mp3.name.startswith("._"):
                continue
            try:
                locals_by_md5.setdefault(file_md5(mp3), mp3)
            except OSError:
                continue

    used_clips: set[str] = set()
    staging = cat_dir / "_align_staging"
    orphan = cat_dir / "_orphan"

    try:
        if not dry_run:
            if staging.is_dir():
                shutil.rmtree(staging)
            staging.mkdir(parents=True, exist_ok=True)
            orphan.mkdir(parents=True, exist_ok=True)

        planned: list[tuple[Path, Path, str, str]] = []
        planned_tracks: set[int] = set()

        local_by_index: dict[int, Path] = {}
        scan_dirs = [cat_dir, orphan] if orphan.is_dir() else [cat_dir]
        for scan in scan_dirs:
            for p in scan.glob("*.mp3"):
                if p.name.startswith("._"):
                    continue
                idx = _legacy_index(p)
                if idx < 9999 and re.search(rf"^{re.escape(slug)}_\d{{3}}\.", p.name):
                    local_by_index.setdefault(idx, p)

        for song in songs:
            track_no = int(song.get("track_no") or 0)
            title = str(song.get("title") or "")
            song_slug = str(song.get("slug") or "")
            dest = cat_dir / f"{song_slug}.mp3"
            local = local_by_index.get(track_no)
            if local is None:
                continue
            planned.append((dest, local, title, "local_index"))
            planned_tracks.add(track_no)
            _log(f"  ✓ {dest.name} ← {local.name} (track {track_no})")

        pending_songs = [s for s in songs if int(s.get("track_no") or 0) not in planned_tracks]

        if pending_songs and not local_only:
            if clips is None:
                raise ValueError("clips required when tracks remain after local index pass")
            with tempfile.TemporaryDirectory(prefix="suno_align_") as tmpdir:
                tmp = Path(tmpdir)
                for song in pending_songs:
                    title = str(song.get("title") or "")
                    song_slug = str(song.get("slug") or "")
                    track_no = int(song.get("track_no") or 0)
                    dest = cat_dir / f"{song_slug}.mp3"
                    clip = _find_clip(clips, title, used_clips)
                    if not clip:
                        report["missing"].append({"track_no": track_no, "title": title})
                        _log(f"  ❌ 无音频: {title}")
                        continue

                    cid = str(clip["id"])
                    used_clips.add(cid)
                    url = str(clip.get("audio_url") or "")
                    tmp_file = tmp / f"{cid}.mp3"
                    if not url or not _download_url(url, tmp_file):
                        report["missing"].append({"track_no": track_no, "title": title, "reason": "download"})
                        _log(f"  ❌ 下载失败: {title}")
                        continue

                    digest = file_md5(tmp_file)
                    src = locals_by_md5.get(digest) or tmp_file
                    source = "local" if digest in locals_by_md5 else "api"
                    planned.append((dest, src, title, source))
                    planned_tracks.add(track_no)
                    _log(f"  ✓ {dest.name} ← {clip.get('title')} ({source})")
        elif pending_songs:
            for song in pending_songs:
                track_no = int(song.get("track_no") or 0)
                title = str(song.get("title") or "")
                report["missing"].append({"track_no": track_no, "title": title})
                _log(f"  ❌ 无本地编号文件: {title}")

        if dry_run:
            report["planned"] = [
                {"dest": str(d), "title": t, "source": s} for d, _, t, s in planned
            ]
            return report

        if not planned:
            _log("  ❌ nothing to align")
            return report

        for dest, src, _title, _source in planned:
            out = staging / dest.name
            shutil.copy2(src, out)

        missing_staged = [
            dest.name for dest, _, _, _ in planned if not (staging / dest.name).is_file()
        ]
        if missing_staged:
            report["error"] = "staging_incomplete"
            _log(f"  ❌ staging incomplete: {missing_staged[:5]}")
            shutil.rmtree(staging, ignore_errors=True)
            return report

        keep_names = {p.name for p, _, _, _ in planned}
        for mp3 in list(cat_dir.glob("*.mp3")):
            if mp3.name.startswith("._") or mp3.name in keep_names:
                continue
            dest_orphan = orphan / mp3.name
            if dest_orphan.exists():
                dest_orphan.unlink()
            mp3.rename(dest_orphan)
            report["orphans"].append(mp3.name)

        for dest, _, title, source in planned:
            staged = staging / dest.name
            if dest.exists():
                dest.unlink()
            staged.rename(dest)
            report["aligned"].append({"file": dest.name, "title": title, "source": source})

        if staging.is_dir():
            shutil.rmtree(staging, ignore_errors=True)
    finally:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
        lock_fh.close()

    return report


def fetch_clips(*, headless: bool) -> list[dict]:
    for name in ("SingletonLock", "SingletonCookie", "SingletonSocket"):
        (PROFILE_DIR / name).unlink(missing_ok=True)
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=headless,
            viewport={"width": 1440, "height": 900},
        )
        page = ctx.new_page()
        dismiss_restore_dialog(page)
        client = SunoApiClient(page, ctx.request)
        client.bootstrap()
        _log("拉取 Suno 歌曲库 …")
        clips = client.fetch_all_clips()
        _log(f"共 {len(clips)} 首")
        ctx.close()
    return clips


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--slug", action="append", help="Variant slug (repeatable)")
    ap.add_argument("--all-complete", action="store_true", help="All variants with 24 mp3")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--headless", action="store_true")
    ap.add_argument("--local-only", action="store_true", help="Map _NNN files only; skip Suno API")
    ap.add_argument("--skip-register", action="store_true")
    args = ap.parse_args()

    slugs: list[str] = list(args.slug or [])
    if args.all_complete:
        slug_pat = re.compile(r"_\d{2}_.+\.mp3$", re.IGNORECASE)
        for v in load_config().all_variants():
            cat = INBOX / v.slug
            if not cat.is_dir():
                continue
            slug_n = sum(1 for p in cat.glob("*.mp3") if slug_pat.search(p.name))
            if slug_n >= 24:
                continue
            legacy_n = sum(
                1 for p in cat.glob("*.mp3")
                if re.search(rf"^{re.escape(v.slug)}_\d{{3}}\.", p.name)
            )
            orphan_n = sum(
                1 for p in (cat / "_orphan").glob("*.mp3")
                if (cat / "_orphan").is_dir() and re.search(rf"^{re.escape(v.slug)}_\d{{3}}\.", p.name)
            )
            if slug_n + legacy_n + orphan_n >= 24:
                slugs.append(v.slug)
    if not slugs:
        ap.error("pass --slug or --all-complete")

    clips: list[dict] | None = None
    if not args.local_only:
        clips = fetch_clips(headless=args.headless)
    results = []
    for slug in slugs:
        _log(f"\n══ align {slug} ══")
        results.append(align_variant(slug, clips, dry_run=args.dry_run, local_only=args.local_only))

    out = REPO / "data/holiday_albums/_align_manifest_report.json"
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _log(f"\nreport: {out}")

    if not args.dry_run and not args.skip_register:
        _log("\nregister holiday albums …")
        import subprocess

        r = subprocess.run(
            [sys.executable, str(REPO / "scripts/music_library/register_holiday_albums.py")],
            cwd=str(REPO),
            check=False,
        )
        if r.returncode == 0:
            subprocess.run(
                [sys.executable, str(REPO / "scripts/music_en/build_en_title_manifest.py")],
                cwd=str(REPO),
                check=False,
            )
        return r.returncode
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
