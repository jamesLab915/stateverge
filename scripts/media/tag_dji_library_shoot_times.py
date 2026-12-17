#!/usr/bin/env python3
"""Tag imported DJI library videos with shoot-time labels.

Parses DJI filenames like ``DJI_20260818111015_0141_D.MP4`` and writes:

1. Per-file sidecar ``<video>.shoot.json`` (next to the MP4)
2. Library index ``shoot_time_index.json`` + ``shoot_time_index.csv`` under each
   ``DJI_素材库`` root
3. Extended attribute ``stateverge.shoot_time`` (ISO local time from filename)
4. macOS Finder user tag ``拍摄:YYYY-MM-DD`` when the volume supports it (APFS)

Usage::

    .venv/bin/python3 scripts/media/tag_dji_library_shoot_times.py
    .venv/bin/python3 scripts/media/tag_dji_library_shoot_times.py --roots /Volumes/SV_CACHE/DJI_素材库
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import plistlib
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
DEFAULT_ROOTS = (
    Path("/Volumes/Stateverge/DJI_素材库"),
    Path("/Volumes/SV_BACKUP/DJI_素材库"),
    Path("/Volumes/SV_CACHE/DJI_素材库"),
    Path("/Volumes/SV_TRANSFER/01_ASSET_LIBRARY/DJI_素材库"),
)
VIDEO_EXTS = {".mp4", ".mov", ".m4v"}
# DJI_YYYYMMDDHHMMSS_NNNN_X.ext  (X = D/W/… letter)
NAME_RE = re.compile(
    r"^DJI_(\d{8})(\d{6})_(\d{4})_([A-Za-z])\.(mp4|mov|m4v)$",
    re.IGNORECASE,
)
XATTR_KEY = "stateverge.shoot_time"
FINDER_TAG_PREFIX = "拍摄:"


def parse_shoot_from_name(name: str) -> dict | None:
    m = NAME_RE.match(name)
    if not m:
        return None
    ymd, hms, seq, variant, _ext = m.groups()
    try:
        local = datetime.strptime(ymd + hms, "%Y%m%d%H%M%S")
    except ValueError:
        return None
    return {
        "shoot_local": local.strftime("%Y-%m-%d %H:%M:%S"),
        "shoot_date": local.strftime("%Y-%m-%d"),
        "shoot_time": local.strftime("%H:%M:%S"),
        "shoot_iso": local.isoformat(timespec="seconds"),
        "seq": seq,
        "variant": variant.upper(),
        "source": "filename",
    }


def iter_videos(root: Path) -> list[Path]:
    out: list[Path] = []
    if not root.is_dir():
        return out
    for dirpath, _, files in os.walk(root):
        for name in files:
            if name.startswith(".") or name.startswith("._"):
                continue
            p = Path(dirpath) / name
            if p.suffix.lower() in VIDEO_EXTS:
                out.append(p)
    return sorted(out)


def write_sidecar(video: Path, meta: dict) -> Path:
    side = video.with_name(video.name + ".shoot.json")
    payload = {
        "file": video.name,
        "path": str(video),
        **meta,
        "tagged_at": datetime.now().isoformat(timespec="seconds"),
    }
    side.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return side


def set_xattr_time(video: Path, shoot_iso: str) -> bool:
    try:
        r = subprocess.run(
            ["xattr", "-w", XATTR_KEY, shoot_iso, str(video)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _read_finder_tags(video: Path) -> list[str]:
    try:
        r = subprocess.run(
            ["xattr", "-px", "com.apple.metadata:_kMDItemUserTags", str(video)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if r.returncode != 0 or not r.stdout.strip():
            return []
        raw = bytes.fromhex(re.sub(r"\s+", "", r.stdout))
        existing = plistlib.loads(raw)
        if not isinstance(existing, list):
            return []
        names = []
        for item in existing:
            if isinstance(item, str):
                names.append(item.split("\n", 1)[0])
            else:
                names.append(str(item))
        return names
    except Exception:
        return []


def set_finder_tag(video: Path, date_tag: str) -> bool:
    """Set/merge Finder user tag like 拍摄:2026-08-18 (best-effort)."""
    tag = f"{FINDER_TAG_PREFIX}{date_tag}"
    names = [n for n in _read_finder_tags(video) if not n.startswith(FINDER_TAG_PREFIX)]
    names.append(tag)
    payload = [f"{n}\n0" for n in names]
    try:
        blob = plistlib.dumps(payload, fmt=plistlib.FMT_BINARY)
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp.write(blob)
            tmp_path = tmp.name
        try:
            r = subprocess.run(
                ["xattr", "-wx", "com.apple.metadata:_kMDItemUserTags", blob.hex(), str(video)],
                capture_output=True,
                text=True,
                timeout=30,
            )
            return r.returncode == 0
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
    except OSError:
        return False


def tag_root(root: Path, *, write_finder: bool) -> dict:
    videos = iter_videos(root)
    rows: list[dict] = []
    stats = {
        "root": str(root),
        "videos": len(videos),
        "tagged": 0,
        "skipped_name": 0,
        "sidecar_ok": 0,
        "xattr_ok": 0,
        "finder_ok": 0,
    }
    for video in videos:
        meta = parse_shoot_from_name(video.name)
        if not meta:
            stats["skipped_name"] += 1
            continue
        write_sidecar(video, meta)
        stats["sidecar_ok"] += 1
        if set_xattr_time(video, meta["shoot_iso"]):
            stats["xattr_ok"] += 1
        if write_finder and set_finder_tag(video, meta["shoot_date"]):
            stats["finder_ok"] += 1
        stats["tagged"] += 1
        try:
            rel = str(video.relative_to(root))
        except ValueError:
            rel = str(video)
        rows.append(
            {
                "relative_path": rel,
                "file": video.name,
                "shoot_local": meta["shoot_local"],
                "shoot_date": meta["shoot_date"],
                "shoot_time": meta["shoot_time"],
                "shoot_iso": meta["shoot_iso"],
                "seq": meta["seq"],
                "variant": meta["variant"],
                "bytes": video.stat().st_size if video.is_file() else 0,
            }
        )

    index = {
        "version": 1,
        "library_root": str(root),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "count": len(rows),
        "videos": rows,
    }
    root.mkdir(parents=True, exist_ok=True)
    json_path = root / "shoot_time_index.json"
    csv_path = root / "shoot_time_index.csv"
    json_path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        fields = [
            "relative_path",
            "file",
            "shoot_local",
            "shoot_date",
            "shoot_time",
            "shoot_iso",
            "seq",
            "variant",
            "bytes",
        ]
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    stats["index_json"] = str(json_path)
    stats["index_csv"] = str(csv_path)
    return stats


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--roots",
        nargs="*",
        type=Path,
        default=None,
        help="DJI_素材库 roots (default: BACKUP + CACHE if mounted)",
    )
    ap.add_argument(
        "--no-finder-tags",
        action="store_true",
        help="Skip Finder user tags (still write sidecar/index/xattr)",
    )
    args = ap.parse_args()
    roots = list(args.roots) if args.roots else [p for p in DEFAULT_ROOTS if p.is_dir()]
    if not roots:
        print("No DJI_素材库 roots mounted", file=sys.stderr)
        return 1

    write_finder = not args.no_finder_tags
    any_ok = False
    for root in roots:
        print(f"== {root} ==")
        stats = tag_root(root, write_finder=write_finder)
        any_ok = True
        print(
            f"  videos={stats['videos']} tagged={stats['tagged']} "
            f"skip_name={stats['skipped_name']} "
            f"sidecar={stats['sidecar_ok']} xattr={stats['xattr_ok']} "
            f"finder={stats['finder_ok']}"
        )
        print(f"  index: {stats['index_json']}")
        print(f"  csv:   {stats['index_csv']}")
    return 0 if any_ok else 1


if __name__ == "__main__":
    sys.exit(main())
