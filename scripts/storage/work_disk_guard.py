#!/usr/bin/env python3
"""Keep the work volumes off their ceiling by reclaiming published derived output.

Only DERIVED artifacts are candidates: rendered MVs, cut deliverables, staged
shorts. Raw footage, source audio and model weights are listed under
``never_touch`` and are never considered. A candidate is reclaimed only when its
publication can be proven from upload evidence (``upload_history.csv`` plus the
per-channel publish ledgers), so nothing is removed before it has shipped.

Deletion stops as soon as the volume clears ``target_free_pct``, so a healthy
disk is a no-op. Dry-run is the default; ``--apply`` is required to unlink.

    # see what would be reclaimed, change nothing
    python3 scripts/storage/work_disk_guard.py

    # reclaim until every volume is above its watermark
    python3 scripts/storage/work_disk_guard.py --apply
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

_REPO = Path(__file__).resolve().parent.parent.parent
POLICY = _REPO / "config" / "stateverge_work_disk_policy_v1.json"
PROTECTED = _REPO / "config" / "protected_paths.json"
RECLAIM_LOG = _REPO / "logs" / "work_disk_guard_reclaimed.jsonl"

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("work_disk_guard")

GiB = 1024.0 ** 3


def _human_gb(n: float) -> str:
    return f"{n / GiB:.1f} GiB"


def _free_pct(path: Path) -> tuple[float, float]:
    """Return (free_pct, free_bytes) for the volume holding ``path``."""
    usage = shutil.disk_usage(path)
    return (usage.free / usage.total) * 100.0, float(usage.free)


def _dir_size(path: Path) -> float:
    total = 0.0
    for root, _dirs, files in os.walk(path, onerror=lambda _e: None):
        for fn in files:
            try:
                total += os.path.getsize(os.path.join(root, fn))
            except OSError:
                continue
    return total


def _load_protected() -> list[str]:
    try:
        data = json.loads(PROTECTED.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return [str(p) for p in data.get("protected_paths", [])]


def _published_names(policy: dict[str, Any]) -> set[str]:
    """Basenames (file and parent-dir) that upload evidence proves have shipped."""
    names: set[str] = set()
    ev = policy.get("publication_evidence", {})

    csv_rel = ev.get("upload_history_csv")
    if csv_rel:
        csv_path = _REPO / csv_rel
        try:
            import csv as _csv

            with csv_path.open(encoding="utf-8", errors="replace") as fh:
                for row in _csv.DictReader(fh):
                    if row.get("status") != "success":
                        continue
                    vp = row.get("video_path") or ""
                    if not vp:
                        continue
                    names.add(os.path.basename(vp))
                    names.add(os.path.basename(os.path.dirname(vp)))
        except OSError as exc:
            log.warning("upload history unreadable (%s): %s", csv_path, exc)

    for led in ev.get("ledgers", []):
        led_path = Path(led) if str(led).startswith("/") else _REPO / led
        try:
            data = json.loads(led_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        blobs: list[Any] = []
        if isinstance(data, dict):
            blobs = list(data.get("entries", {}).values()) + list(data.get("produced", []))
        for item in blobs:
            if not isinstance(item, dict):
                continue
            for key in ("audio_path", "song", "out", "video_path", "mv_path"):
                val = item.get(key)
                if isinstance(val, str) and val:
                    names.add(os.path.basename(val))
    return names


def _is_published(entry: Path, published: set[str]) -> bool:
    if entry.name in published:
        return True
    if entry.is_dir():
        try:
            for child in entry.iterdir():
                if child.suffix.lower() in (".mp4", ".mov", ".m4a", ".mp3") and child.name in published:
                    return True
        except OSError:
            return False
    return False


def _candidates(root_cfg: dict[str, Any], published: set[str], *,
                require_proof: bool) -> list[tuple[Path, float, float]]:
    """Return [(path, size_bytes, mtime)] eligible for reclaim, oldest first."""
    root = Path(root_cfg["path"])
    if not root.is_dir():
        return []
    gran = root_cfg.get("granularity", "dir")
    keep = int(root_cfg.get("keep_recent", 5))
    min_age = float(root_cfg.get("min_age_days", 7)) * 86400.0
    now = time.time()

    try:
        entries = [p for p in root.iterdir() if (p.is_dir() if gran == "dir" else p.is_file())]
    except OSError as exc:
        log.warning("cannot list %s: %s", root, exc)
        return []

    scored: list[tuple[Path, float]] = []
    for p in entries:
        try:
            scored.append((p, p.stat().st_mtime))
        except OSError:
            continue
    scored.sort(key=lambda t: t[1], reverse=True)

    out: list[tuple[Path, float, float]] = []
    for p, mtime in scored[keep:]:
        if now - mtime < min_age:
            continue
        if require_proof and not _is_published(p, published):
            continue
        size = _dir_size(p) if p.is_dir() else float(p.stat().st_size)
        out.append((p, size, mtime))
    out.sort(key=lambda t: t[2])
    return out


def _blocked(path: Path, never: list[str], protected: list[str]) -> str:
    s = str(path)
    for n in never + protected:
        if s == n or s.startswith(n.rstrip("/") + "/"):
            return n
    return ""


def _record(entry: dict[str, Any]) -> None:
    try:
        RECLAIM_LOG.parent.mkdir(parents=True, exist_ok=True)
        with RECLAIM_LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as exc:
        log.warning("reclaim log write failed: %s", exc)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true",
                    help="Actually delete. Without this nothing is removed.")
    ap.add_argument("--volume", default="",
                    help="Limit to one volume, e.g. /Volumes/SV_CACHE.")
    ap.add_argument("--json", action="store_true", help="Emit a machine-readable summary.")
    args = ap.parse_args()

    try:
        policy = json.loads(POLICY.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        log.error("cannot read policy %s: %s", POLICY, exc)
        return 2

    safety = policy.get("safety", {})
    require_proof = bool(safety.get("require_published_proof", True))
    cap_gb = float(safety.get("max_delete_per_run_gb", 300.0))
    cap_items = int(safety.get("max_delete_per_run_items", 200))
    never = [str(p) for p in policy.get("never_touch", [])]
    protected = _load_protected() if safety.get("honor_protected_paths_json", True) else []

    published = _published_names(policy)
    log.info("publication evidence: %d known shipped names", len(published))

    volumes = policy.get("volumes", {})
    if args.volume:
        volumes = {k: v for k, v in volumes.items() if k == args.volume}

    summary: dict[str, Any] = {"mode": "apply" if args.apply else "dry_run", "volumes": {}}
    freed_total = 0.0
    removed_total = 0

    for vol, thresholds in volumes.items():
        vpath = Path(vol)
        if not vpath.is_dir():
            log.warning("%s not mounted; skipped", vol)
            summary["volumes"][vol] = {"status": "not_mounted"}
            continue

        pct, free_b = _free_pct(vpath)
        target = float(thresholds.get("target_free_pct", 15.0))
        crit = float(thresholds.get("critical_free_pct", 5.0))
        state = "critical" if pct < crit else ("low" if pct < target else "ok")
        log.info("---- %s ---- free %.2f%% (%s) target %.1f%% [%s]",
                 vol, pct, _human_gb(free_b), target, state)

        vol_summary: dict[str, Any] = {
            "free_pct_before": round(pct, 3), "target_free_pct": target,
            "state": state, "reclaimed_gb": 0.0, "removed": [],
        }
        if state == "ok":
            log.info("above watermark; nothing to do")
            summary["volumes"][vol] = vol_summary
            continue

        # Need this many bytes to clear the watermark.
        usage = shutil.disk_usage(vpath)
        need = max(0.0, (target / 100.0) * usage.total - usage.free)
        log.info("need to reclaim %s to reach watermark", _human_gb(need))

        pool: list[tuple[Path, float, float, dict[str, Any]]] = []
        for root_cfg in policy.get("derived_roots", []):
            if not str(root_cfg.get("path", "")).startswith(vol):
                continue
            for p, size, mtime in _candidates(root_cfg, published, require_proof=require_proof):
                blocked_by = _blocked(p, never, protected)
                if blocked_by:
                    log.info("  skip (protected by %s): %s", blocked_by, p)
                    continue
                pool.append((p, size, mtime, root_cfg))
        pool.sort(key=lambda t: t[2])

        if not pool:
            log.warning("below watermark but no reclaimable published derived output found")
            log.warning("remaining growth is raw material — needs a human decision")
            summary["volumes"][vol] = vol_summary
            continue

        freed = 0.0
        for p, size, mtime, root_cfg in pool:
            if freed >= need:
                break
            if removed_total >= cap_items or (freed_total + size) / GiB > cap_gb:
                log.warning("per-run safety cap reached; stopping")
                break
            age_d = (time.time() - mtime) / 86400.0
            log.info("  %s %s (%s, %.1fd old)",
                     "DELETE" if args.apply else "would delete",
                     p.name, _human_gb(size), age_d)
            if args.apply:
                try:
                    if p.is_dir():
                        shutil.rmtree(p)
                    else:
                        p.unlink()
                except OSError as exc:
                    log.error("  delete failed: %s", exc)
                    continue
                _record({
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                    "path": str(p), "bytes": size, "volume": vol,
                    "age_days": round(age_d, 2),
                    "regenerable_from": root_cfg.get("regenerable_from", ""),
                })
            freed += size
            freed_total += size
            removed_total += 1
            vol_summary["removed"].append({"path": str(p), "gb": round(size / GiB, 3)})

        vol_summary["reclaimed_gb"] = round(freed / GiB, 3)
        after_pct = _free_pct(vpath)[0] if args.apply else pct + (freed / usage.total) * 100.0
        vol_summary["free_pct_after"] = round(after_pct, 3)
        log.info("reclaimed %s -> free %.2f%%%s",
                 _human_gb(freed), after_pct, "" if args.apply else " (projected)")
        if after_pct < target:
            log.warning("still below watermark after reclaim; raw material needs a human decision")
        summary["volumes"][vol] = vol_summary

    summary["reclaimed_gb_total"] = round(freed_total / GiB, 3)
    summary["items_total"] = removed_total
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    if not args.apply and removed_total:
        log.info("dry run — re-run with --apply to reclaim %s", _human_gb(freed_total))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
