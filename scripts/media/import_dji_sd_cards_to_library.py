#!/usr/bin/env python3
"""Auto-ingest DJI / Osmo Action SD cards into the DJI material library.

When ``/Volumes/OsmoAction``, ``/Volumes/Untitled``, or ``/Volumes/SD_Card``
is mounted (with ``DCIM/``), copy video files into ``SV_BACKUP/DJI_素材库``
(fallback: ``SV_CACHE``, then ``SV_TRANSFER``), verify byte size, then delete
the source file on the card.

Designed for LaunchAgent polling (``StartInterval``). Concurrent runs are
blocked with a lock file.

Usage::

    .venv/bin/python3 scripts/media/import_dji_sd_cards_to_library.py
    .venv/bin/python3 scripts/media/import_dji_sd_cards_to_library.py --dry-run
"""
from __future__ import annotations

import argparse
import fcntl
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO / "scripts" / "media") not in sys.path:
    sys.path.insert(0, str(_REPO / "scripts" / "media"))
VIDEO_EXTS = {".mp4", ".mov", ".m4v"}
CARD_VOLUME_NAMES = ("OsmoAction", "Untitled", "SD_Card")
DEST_CANDIDATES = (
    Path("/Volumes/SV_BACKUP/DJI_素材库/SD_Card/DCIM"),
    Path("/Volumes/SV_CACHE/DJI_素材库/SD_Card/DCIM"),
    Path("/Volumes/SV_TRANSFER/01_ASSET_LIBRARY/DJI_素材库/SD_Card/DCIM"),
)
# Prefer BACKUP when it has room; otherwise CACHE, then TRANSFER.
FREE_MARGIN_BYTES = 20 * 1024**3  # leave ~20GB headroom
LOCK_PATH = _REPO / "logs" / "system" / "dji_sd_card_ingest.lock"
LOG_PATH = _REPO / "logs" / "system" / "dji_sd_card_ingest.log"
# Ignore cards that appear then disappear during mount bounce.
STABLE_WAIT_SEC = 3.0
STABLE_CHECKS = 2


def log(msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def acquire_lock() -> object | None:
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    fh = open(LOCK_PATH, "a+", encoding="utf-8")
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        fh.close()
        return None
    fh.seek(0)
    fh.truncate()
    fh.write(f"pid={os.getpid()} started={datetime.now().isoformat()}\n")
    fh.flush()
    return fh


def release_lock(fh: object | None) -> None:
    if fh is None:
        return
    try:
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)  # type: ignore[attr-defined]
    except OSError:
        pass
    try:
        fh.close()  # type: ignore[attr-defined]
    except OSError:
        pass


def resolve_dest(*, need_bytes: int = 0) -> Path | None:
    """Pick a mounted DJI library root.

    Prefer SV_BACKUP when it has enough free space for ``need_bytes`` (+ margin);
    otherwise use SV_CACHE. If ``need_bytes`` is 0, keep legacy order (BACKUP first).
    """
    mounted: list[Path] = []
    for d in DEST_CANDIDATES:
        vol = Path("/Volumes") / d.parts[2]
        if vol.is_dir() and d.parent.parent.is_dir():
            try:
                d.mkdir(parents=True, exist_ok=True)
            except OSError:
                continue
            mounted.append(d)
    if not mounted:
        return None
    if need_bytes <= 0:
        return mounted[0]

    required = need_bytes + FREE_MARGIN_BYTES
    for d in mounted:
        vol = Path("/Volumes") / d.parts[2]
        try:
            free = shutil.disk_usage(vol).free
        except OSError:
            continue
        if free >= required:
            return d
    # Nothing has enough room — still return the largest free volume so copy
    # progresses until space runs out (caller will see copy_fail).
    best = None
    best_free = -1
    for d in mounted:
        vol = Path("/Volumes") / d.parts[2]
        try:
            free = shutil.disk_usage(vol).free
        except OSError:
            continue
        if free > best_free:
            best_free = free
            best = d
    return best


def find_existing_library_copy(rel: Path, size: int) -> Path | None:
    """Return matching file under any DEST_CANDIDATES library (size-verified)."""
    for root in DEST_CANDIDATES:
        cand = root / rel
        try:
            if cand.is_file() and cand.stat().st_size == size:
                return cand
        except OSError:
            continue
    return None


def card_roots() -> list[Path]:
    out: list[Path] = []
    for name in CARD_VOLUME_NAMES:
        root = Path("/Volumes") / name
        dcim = root / "DCIM"
        if root.is_dir() and dcim.is_dir():
            out.append(root)
    return out


def volume_stable(root: Path) -> bool:
    """Require DCIM size to stay unchanged briefly (mount bounce guard)."""
    dcim = root / "DCIM"
    sizes: list[int] = []
    for _ in range(STABLE_CHECKS):
        total = 0
        try:
            for dirpath, _, files in os.walk(dcim):
                for name in files:
                    if name.startswith(".") or name.startswith("._"):
                        continue
                    try:
                        total += (Path(dirpath) / name).stat().st_size
                    except OSError:
                        return False
        except OSError:
            return False
        sizes.append(total)
        time.sleep(STABLE_WAIT_SEC)
    return len(set(sizes)) == 1


def iter_card_videos(card_root: Path) -> list[Path]:
    dcim = card_root / "DCIM"
    files: list[Path] = []
    for p in dcim.rglob("*"):
        if not p.is_file():
            continue
        if p.name.startswith(".") or p.name.startswith("._"):
            continue
        if p.suffix.lower() not in VIDEO_EXTS:
            continue
        files.append(p)
    return sorted(files, key=lambda p: p.name)


def notify(title: str, body: str) -> None:
    try:
        import subprocess

        def _esc(s: str) -> str:
            return s.replace("\\", "\\\\").replace('"', '\\"')

        subprocess.run(
            [
                "osascript",
                "-e",
                f'display notification "{_esc(body)}" with title "{_esc(title)}"',
            ],
            check=False,
            capture_output=True,
            timeout=10,
        )
    except Exception:
        pass


def rel_under_dcim(src: Path) -> Path | None:
    parts = src.parts
    if "DCIM" not in parts:
        return None
    idx = parts.index("DCIM")
    return Path(*parts[idx + 1 :])


def import_one(src: Path, dest_root: Path, *, dry_run: bool) -> str:
    """Copy+verify+delete one video. Returns status token."""
    rel = rel_under_dcim(src)
    if rel is None:
        return "skip_no_dcim"

    dest_final = dest_root / rel
    dest_final.parent.mkdir(parents=True, exist_ok=True)

    try:
        src_sz = src.stat().st_size
    except OSError as exc:
        log(f"SKIP stat_fail {src}: {exc}")
        return "stat_fail"

    if dest_final.is_file():
        try:
            if dest_final.stat().st_size == src_sz:
                # Already in library — safe to remove card copy.
                if dry_run:
                    log(f"DRY-RUN would delete already-imported {src}")
                    return "already_dry"
                src.unlink()
                log(f"DELETE already-imported source {src}")
                return "already"
        except OSError:
            pass

    # Also treat same-size copy in the other library (BACKUP↔CACHE) as done.
    other = find_existing_library_copy(rel, src_sz)
    if other is not None and other.resolve() != dest_final.resolve():
        if dry_run:
            log(f"DRY-RUN would delete already-imported {src} (in {other})")
            return "already_dry"
        try:
            src.unlink()
            log(f"DELETE already-imported source {src} (matched {other})")
            return "already"
        except OSError as exc:
            log(f"WARN already in library but delete failed {src}: {exc}")
            return "delete_fail"

    if dry_run:
        log(f"DRY-RUN would import {src} -> {dest_final} ({src_sz / 1e9:.2f}GB)")
        return "dry_run"

    dest_part = dest_final.with_name(dest_final.name + ".part")
    if dest_part.exists():
        try:
            dest_part.unlink()
        except OSError:
            pass

    try:
        shutil.copy2(src, dest_part)
        part_sz = dest_part.stat().st_size
        if part_sz != src_sz:
            raise OSError(f"size_mismatch src={src_sz} part={part_sz}")
        os.replace(dest_part, dest_final)
    except OSError as exc:
        log(f"FAIL copy/verify {src}: {exc}")
        if dest_part.exists():
            try:
                dest_part.unlink()
            except OSError:
                pass
        return "copy_fail"

    try:
        src.unlink()
    except OSError as exc:
        log(f"WARN imported ok but delete failed {src}: {exc}")
        return "delete_fail"

    log(f"OK {src.name} -> {dest_final} ({src_sz / 1e9:.2f}GB)")
    try:
        from tag_dji_library_shoot_times import parse_shoot_from_name, set_finder_tag, set_xattr_time, write_sidecar

        meta = parse_shoot_from_name(dest_final.name)
        if meta:
            write_sidecar(dest_final, meta)
            set_xattr_time(dest_final, meta["shoot_iso"])
            set_finder_tag(dest_final, meta["shoot_date"])
    except Exception as exc:  # noqa: BLE001 — tagging must never fail the ingest
        log(f"WARN shoot-time tag failed {dest_final.name}: {exc}")
    return "ok"


def run(*, dry_run: bool = False) -> int:
    lock = acquire_lock()
    if lock is None:
        log("SKIP another ingest already running")
        return 0
    try:
        cards = card_roots()
        if not cards:
            return 0

        # Estimate bytes still needed (skip files already in either library).
        need_bytes = 0
        for card in cards:
            for src in iter_card_videos(card):
                rel = rel_under_dcim(src)
                if rel is None:
                    continue
                try:
                    sz = src.stat().st_size
                except OSError:
                    continue
                if find_existing_library_copy(rel, sz) is None:
                    need_bytes += sz

        dest = resolve_dest(need_bytes=need_bytes)
        if dest is None:
            log("SKIP no DJI library destination mounted (BACKUP/CACHE)")
            return 0

        vol = Path("/Volumes") / dest.parts[2]
        try:
            free = shutil.disk_usage(vol).free
        except OSError:
            free = 0
        log(
            f"dest={dest} need_gb={need_bytes / 1e9:.1f} "
            f"free_gb={free / 1e9:.1f} on {vol.name}"
        )
        if need_bytes and free < need_bytes + FREE_MARGIN_BYTES:
            log(
                f"WARN destination free space may be insufficient "
                f"(need≈{need_bytes / 1e9:.1f}GB + margin, free={free / 1e9:.1f}GB)"
            )

        total_ok = 0
        total_fail = 0
        for card in cards:
            if not volume_stable(card):
                log(f"SKIP unstable mount {card}")
                continue
            videos = iter_card_videos(card)
            if not videos:
                log(f"OK {card.name}: no videos")
                continue
            log(f"INGEST {card.name}: {len(videos)} video(s)")
            for src in videos:
                # Card may unplug mid-run
                if not card.is_dir():
                    log(f"ABORT card unmounted {card.name}")
                    break
                status = import_one(src, dest, dry_run=dry_run)
                if status in {"ok", "already", "already_dry", "dry_run"}:
                    total_ok += 1
                elif status in {"copy_fail", "delete_fail", "stat_fail"}:
                    total_fail += 1
            # leftover videos?
            left = iter_card_videos(card) if card.is_dir() else []
            if not dry_run and card.is_dir() and not left and total_ok:
                notify(
                    "StateVerge DJI 卡导入",
                    f"{card.name} 视频已导入并清空 ({total_ok} 个)",
                )
                log(f"DONE {card.name}: cleared")
            elif left:
                log(f"LEFT {card.name}: {len(left)} still on card")

        if total_fail:
            log(f"SUMMARY ok={total_ok} fail={total_fail}")
            return 1
        if total_ok:
            log(f"SUMMARY ok={total_ok}")
        return 0
    finally:
        release_lock(lock)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    return run(dry_run=bool(args.dry_run))


if __name__ == "__main__":
    sys.exit(main())
