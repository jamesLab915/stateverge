#!/usr/bin/env python3
"""
Holiday Suno batch generator (PiAPI only).

  export PIAPI_API_KEY=...   # or data/holiday_albums/.piapi_key
  python generate.py --batch ../data/holiday_albums/_suno_queue.csv \\
      --output-dir /Volumes/SV_CACHE/inbox/suno
  python generate.py --batch queue.csv --batch-limit 1
"""
from __future__ import annotations

import argparse
import csv
import logging
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
REPO_DIR = ROOT_DIR.parent
OUTPUT_DIR = ROOT_DIR / "data" / "output"
LOGS_DIR = ROOT_DIR / "data" / "logs"

sys.path.insert(0, str(REPO_DIR / "scripts" / "suno"))
from piapi_client import PiAPIClient, PiAPIClip  # noqa: E402

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOGS_DIR / "pipeline.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("suno")

PIAPI_MV = os.getenv("PIAPI_SUNO_MV", "chirp-crow")
WAIT_TIMEOUT = int(os.getenv("SUNO_TIMEOUT", "300"))
BATCH_SLEEP = float(os.getenv("SUNO_BATCH_SLEEP", "8"))
INBOX_ROOT: Path | None = None

CSV_FIELDS = [
    "title", "prompt", "tags", "is_custom", "make_instrumental",
    "channel", "language", "status", "suno_id", "file_path", "error",
]


def _sanitize(text: str) -> str:
    repl = {"→": "->", "—": "-", "–": "-", "’": "'", "‘": "'", "“": '"', "”": '"'}
    out = text
    for a, b in repl.items():
        out = out.replace(a, b)
    return out.encode("ascii", "ignore").decode("ascii")


def _file_md5(path: Path) -> str:
    from suno_dedup import file_md5
    return file_md5(path)


def _global_md5_set(root: Path) -> set[str]:
    from suno_dedup import global_hash_set
    return global_hash_set(root)


def _next_inbox_path(channel: str) -> Path | None:
    if not INBOX_ROOT or not channel:
        return None
    cat_dir = INBOX_ROOT / channel
    cat_dir.mkdir(parents=True, exist_ok=True)
    pat = re.compile(rf"^{re.escape(channel)}_(\d{{3}})\.mp3$", re.I)
    nums = [int(m.group(1)) for f in cat_dir.iterdir() if (m := pat.match(f.name))]
    seq = (max(nums) + 1) if nums else 1
    return cat_dir / f"{channel}_{seq:03d}.mp3"


def _download_file(url: str, dest: Path, desc: str = "") -> bool:
    if dest.exists() and dest.stat().st_size > 10_000:
        log.info("Already exists: %s", dest.name)
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        log.info("Downloading %s → %s", desc or url[:60], dest)
        urllib.request.urlretrieve(url, dest)
        return dest.stat().st_size > 1000
    except Exception as e:
        log.error("Download failed: %s", e)
        dest.unlink(missing_ok=True)
        return False


def generate_one(
    client: PiAPIClient,
    *,
    prompt: str,
    title: str,
    tags: str,
    is_custom: bool,
    make_instrumental: bool,
    channel: str,
) -> dict | None:
    prompt, tags, title = _sanitize(prompt), _sanitize(tags), _sanitize(title)
    log.info("Generating: %s", title or prompt[:50])

    clips = client.generate(
        prompt=prompt,
        title=title,
        tags=tags,
        is_custom=is_custom,
        make_instrumental=make_instrumental,
        mv=PIAPI_MV,
        timeout_sec=WAIT_TIMEOUT,
    )
    if not clips:
        return None

    clip = clips[0]
    log.info("Clip ready: %s (%s)", clip.id, clip.status)
    if not clip.audio_url:
        return None

    known = _global_md5_set(INBOX_ROOT) if INBOX_ROOT else set()
    inbox_path = _next_inbox_path(channel)
    audio_path = inbox_path or OUTPUT_DIR / f"{title.replace(' ', '_')[:40]}_{clip.id[:8]}.mp3"

    if not _download_file(clip.audio_url, audio_path, desc=title):
        return None

    digest = _file_md5(audio_path)
    if INBOX_ROOT and digest in known:
        log.warning("Duplicate MD5 — discard %s", audio_path.name)
        audio_path.unlink(missing_ok=True)
        return None

    log.info("✓ %s (%.1f MB)", audio_path.name, audio_path.stat().st_size / 1e6)
    return {"suno_id": clip.id, "title": title, "file_path": str(audio_path)}


def _write_csv(path: Path, rows: list[dict]) -> None:
    keys = list(CSV_FIELDS)
    for row in rows:
        for k in row:
            if k not in keys:
                keys.append(k)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def run_batch(csv_path: str, *, limit: int = 0, only_pending: bool = True) -> dict:
    path = Path(csv_path)
    if not path.is_file():
        return {"error": "file not found"}

    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    for r in rows:
        if r.get("status") == "running":
            fp = (r.get("file_path") or "").strip()
            r["status"] = "done" if fp and Path(fp).is_file() else "pending"

    selected = [r for r in rows if (r.get("status") or "pending").lower() == "pending" or not only_pending]
    if limit:
        selected = selected[:limit]

    log.info("Batch: %d rows (of %d total)", len(selected), len(rows))
    stats = {"total": len(selected), "done": 0, "failed": 0, "skipped": 0}
    client = PiAPIClient()

    for n, row in enumerate(selected, 1):
        prompt = (row.get("prompt") or "").strip()
        title = (row.get("title") or "").strip()
        if not prompt:
            row["status"] = "skipped"
            stats["skipped"] += 1
            continue

        row["status"] = "running"
        _write_csv(path, rows)

        try:
            result = generate_one(
                client,
                prompt=prompt,
                title=title,
                tags=row.get("tags", ""),
                is_custom=(row.get("is_custom", "false").lower() == "true"),
                make_instrumental=(row.get("make_instrumental", "true").lower() == "true"),
                channel=row.get("channel", "StateVerge"),
            )
            if result and result.get("file_path"):
                row.update(status="done", suno_id=result["suno_id"], file_path=result["file_path"], error="")
                stats["done"] += 1
                log.info("✓ [%d/%d] %s", n, len(selected), title)
            else:
                row.update(status="failed", error="no clip downloaded")
                stats["failed"] += 1
        except Exception as e:
            log.error("Row failed: %s", e)
            row.update(status="failed", error=str(e)[:200])
            stats["failed"] += 1

        _write_csv(path, rows)
        if n < len(selected):
            time.sleep(BATCH_SLEEP)

    log.info("Batch complete: %s", stats)
    return stats


def main() -> None:
    global INBOX_ROOT
    p = argparse.ArgumentParser(description="Holiday Suno batch (PiAPI)")
    p.add_argument("--batch", required=True, metavar="CSV")
    p.add_argument("--batch-limit", type=int, default=0)
    p.add_argument("--output-dir", type=Path, default=None)
    p.add_argument("--credits", action="store_true")
    args = p.parse_args()

    if args.output_dir:
        INBOX_ROOT = args.output_dir.expanduser().resolve()
        INBOX_ROOT.mkdir(parents=True, exist_ok=True)

    if args.credits:
        print(PiAPIClient().account_info())
        return

    stats = run_batch(args.batch, limit=args.batch_limit)
    print(f"\nDone: {stats.get('done', 0)}  Failed: {stats.get('failed', 0)}")
    if INBOX_ROOT:
        print(f"Inbox: {INBOX_ROOT}")


if __name__ == "__main__":
    main()
