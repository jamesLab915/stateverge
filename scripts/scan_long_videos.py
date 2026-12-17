#!/usr/bin/env python3
"""Recursive scan for video files longer than N minutes on StateVerge volumes.

Default roots: ``SV_CACHE``, ``SV_TRANSFER``, and ``STATEVERGE_VOL/NYC/video`` when mounted.
Writes JSON + Markdown report under ``SV_CACHE/logs/``.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parent.parent
_SRC = _REPO / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from utils.storage_paths import (  # noqa: E402
    get_nyc_video_root,
    get_stateverge_volume,
    get_sv_cache,
    get_sv_transfer,
)

VIDEO_EXTS = frozenset(
    {
        ".mp4",
        ".mov",
        ".m4v",
        ".mkv",
        ".webm",
        ".avi",
        ".wmv",
        ".mpg",
        ".mpeg",
        ".mts",
        ".m2ts",
        ".ts",
        ".3gp",
        ".flv",
    }
)

SKIP_DIR_NAMES = frozenset(
    {
        ".git",
        ".venv",
        ".venv_audio",
        "node_modules",
        "__pycache__",
        "envato_browser_profile",
        "suno_browser_profile",
        "ChromeFeatureState",
        "police_clips",
        "_rejected_false_positive",
        ".police_scan_cache",
        "renders",
        "publish_pack",
        "jobs",
    }
)

FFPROBE = os.environ.get("FFPROBE_BIN") or "ffprobe"


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _fmt_dur(sec: float) -> str:
    m = int(sec // 60)
    s = int(sec % 60)
    h = m // 60
    m = m % 60
    if h:
        return f"{h}h{m:02d}m{s:02d}s"
    return f"{m}m{s:02d}s"


def probe_duration_sec(path: Path, *, timeout: float) -> float | None:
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
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    try:
        return float((r.stdout or "").strip())
    except ValueError:
        return None


def default_roots() -> list[Path]:
    roots: list[Path] = []
    for getter in (get_sv_cache, get_sv_transfer):
        try:
            p = getter(verbose=False)
            if p.is_dir():
                roots.append(p.resolve())
        except Exception:
            pass
    try:
        nyc = get_nyc_video_root()
        if nyc.is_dir():
            roots.append(nyc.resolve())
    except Exception:
        pass
    try:
        sv = get_stateverge_volume()
        nyc2 = sv / "NYC" / "video"
        if nyc2.is_dir() and nyc2.resolve() not in roots:
            roots.append(nyc2.resolve())
    except Exception:
        pass
    seen: set[str] = set()
    out: list[Path] = []
    for r in roots:
        k = str(r)
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def should_skip_dir(name: str) -> bool:
    low = name.lower()
    if name.startswith(".") and name not in (".", ".."):
        return True
    if low in SKIP_DIR_NAMES:
        return True
    if "browser_profile" in low or low.endswith("_cache"):
        return True
    return False


def iter_videos(roots: list[Path]) -> list[Path]:
    found: list[Path] = []
    for root in roots:
        if not root.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(root, topdown=True):
            dirnames[:] = [d for d in dirnames if not should_skip_dir(d)]
            for fn in filenames:
                if fn.startswith("._") or fn.startswith("."):
                    continue
                suf = Path(fn).suffix.lower()
                if suf not in VIDEO_EXTS:
                    continue
                found.append(Path(dirpath) / fn)
    found.sort(key=lambda p: str(p).lower())
    return found


def _classify_one(
    path: Path,
    *,
    min_sec: float,
    probe_timeout: float,
) -> dict[str, Any]:
    row: dict[str, Any] = {"path": str(path)}
    try:
        st = path.stat()
        row["size_bytes"] = st.st_size
        row["mtime"] = st.st_mtime
    except OSError as exc:
        row["error"] = f"stat:{exc!r}"
        return row
    dur = probe_duration_sec(path, timeout=probe_timeout)
    if dur is None:
        row["error"] = "probe_failed"
        return row
    row["duration_sec"] = round(dur, 3)
    row["duration_human"] = _fmt_dur(dur)
    if dur >= min_sec:
        row["qualified"] = True
    else:
        row["qualified"] = False
    return row


def run_scan(
    *,
    roots: list[Path],
    minutes: float,
    workers: int,
    probe_timeout: float,
    limit_probe: int,
) -> dict[str, Any]:
    min_sec = float(minutes) * 60.0
    files = iter_videos(roots)
    to_probe = files[:limit_probe] if limit_probe > 0 else files
    qualified: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    short_count = 0
    t0 = time.monotonic()

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futs = {
            pool.submit(
                _classify_one,
                p,
                min_sec=min_sec,
                probe_timeout=probe_timeout,
            ): p
            for p in to_probe
        }
        done = 0
        for fut in as_completed(futs):
            done += 1
            if done % 50 == 0:
                print(f"[scan] probed {done}/{len(to_probe)}", flush=True)
            row = fut.result()
            if row.get("error"):
                errors.append(row)
                continue
            if row.get("qualified"):
                qualified.append(row)
            else:
                short_count += 1

    qualified.sort(key=lambda r: float(r.get("duration_sec") or 0), reverse=True)
    return {
        "generated_at": _utc(),
        "threshold_minutes": minutes,
        "threshold_sec": min_sec,
        "roots": [str(r) for r in roots],
        "files_discovered": len(files),
        "files_probed": len(to_probe),
        "qualified_count": len(qualified),
        "below_threshold_count": short_count,
        "probe_errors": len(errors),
        "elapsed_sec": round(time.monotonic() - t0, 2),
        "qualified": qualified,
        "errors_sample": errors[:30],
    }


def write_reports(body: dict[str, Any], *, cache: Path) -> tuple[Path, Path]:
    logs = cache / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    mins = int(body.get("threshold_minutes") or 40)
    json_path = logs / f"long_videos_over_{mins}min.json"
    md_path = logs / f"long_videos_over_{mins}min.md"
    json_path.write_text(json.dumps(body, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        f"# Videos longer than {mins} minutes",
        "",
        f"- generated_at: `{body.get('generated_at')}`",
        f"- roots: {', '.join(f'`{r}`' for r in body.get('roots') or [])}",
        f"- discovered: **{body.get('files_discovered')}**",
        f"- probed: **{body.get('files_probed')}**",
        f"- qualified (≥{mins} min): **{body.get('qualified_count')}**",
        f"- probe_errors: **{body.get('probe_errors')}**",
        f"- elapsed_sec: {body.get('elapsed_sec')}",
        "",
        "## Qualified files",
        "",
    ]
    for row in body.get("qualified") or []:
        lines.append(
            f"- `{row.get('duration_human')}` · {row.get('size_bytes', 0) // (1024 * 1024)} MB · `{row.get('path')}`"
        )
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, md_path


def main() -> int:
    ap = argparse.ArgumentParser(description="Scan volumes for videos longer than N minutes.")
    ap.add_argument("--minutes", type=float, default=40.0, help="Minimum duration (default: 40).")
    ap.add_argument("--root", action="append", default=[], help="Extra root (repeatable). Defaults to SV_CACHE + SV_TRANSFER + NYC/video.")
    ap.add_argument("--workers", type=int, default=4, help="Parallel ffprobe workers.")
    ap.add_argument("--probe-timeout", type=float, default=120.0)
    ap.add_argument("--limit-probe", type=int, default=0, help="Cap files to probe (0 = all).")
    ap.add_argument("--no-report", action="store_true")
    args = ap.parse_args()

    roots = [Path(r).expanduser().resolve() for r in args.root] if args.root else default_roots()
    if not roots:
        print("ERROR: no scan roots (mount SV_CACHE / SV_TRANSFER?)", file=sys.stderr)
        return 2

    print(f"[scan] roots={len(roots)} threshold>{args.minutes}min workers={args.workers}", flush=True)
    body = run_scan(
        roots=roots,
        minutes=float(args.minutes),
        workers=int(args.workers),
        probe_timeout=float(args.probe_timeout),
        limit_probe=int(args.limit_probe),
    )
    if not args.no_report:
        try:
            jp, mp = write_reports(body, cache=get_sv_cache(verbose=False))
            body["report_json"] = str(jp)
            body["report_md"] = str(mp)
            print(f"[scan] report: {jp}", flush=True)
            print(f"[scan] report: {mp}", flush=True)
        except OSError as exc:
            body["report_write_error"] = repr(exc)

    print(json.dumps(
        {
            "qualified_count": body.get("qualified_count"),
            "files_discovered": body.get("files_discovered"),
            "files_probed": body.get("files_probed"),
            "elapsed_sec": body.get("elapsed_sec"),
            "report_json": body.get("report_json"),
            "report_md": body.get("report_md"),
        },
        indent=2,
        ensure_ascii=False,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
