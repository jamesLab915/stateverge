#!/usr/bin/env python3
"""Export holiday Suno prompts to a resumable CSV queue for suno_pipeline/generate.py."""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from agents.holiday_albums.spec import load_config

INBOX = Path("/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno")
DEFAULT_CSV = REPO / "data/holiday_albums/_suno_queue.csv"

CSV_FIELDS = [
    "title", "prompt", "tags", "is_custom", "make_instrumental",
    "channel", "language", "status", "suno_id", "file_path", "error",
]


def _canonical_count(category: str) -> int:
    d = INBOX / category
    if not d.is_dir():
        return 0
    pat = re.compile(rf"^{re.escape(category)}_(\d{{3}})\.mp3$", re.I)
    return sum(1 for f in d.iterdir() if f.is_file() and pat.match(f.name))


def _load_existing(csv_path: Path) -> dict[tuple[str, str], dict]:
    if not csv_path.is_file():
        return {}
    out: dict[tuple[str, str], dict] = {}
    with csv_path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row.get("channel", ""), row.get("title", ""))
            out[key] = row
    return out


def build_rows(holidays: list[str] | None = None) -> list[dict]:
    cfg = load_config()
    existing = {}
    rows: list[dict] = []

    for hk in cfg.holiday_keys():
        if holidays and hk not in holidays:
            continue
        prompts_path = REPO / "data/holiday_albums" / hk / f"{hk}_suno_prompts.json"
        if not prompts_path.is_file():
            continue
        entries = json.loads(prompts_path.read_text(encoding="utf-8"))
        for entry in entries:
            if "category" not in entry:
                continue
            cat = entry["category"]
            variants = entry.get("prompt_variants") or []
            instrumental = "true" if entry.get("no_vocals", False) else "false"
            have = _canonical_count(cat)
            for i, raw in enumerate(variants):
                if isinstance(raw, str):
                    v = {"prompt": raw, "title": f"{cat}_{i+1:02d}"}
                else:
                    v = dict(raw)
                title = (v.get("title") or f"{cat}_{i+1:02d}").strip()
                style = (v.get("style") or entry.get("style") or "").strip()
                prompt = (v.get("prompt") or entry.get("prompt") or "").strip()
                if style and style not in prompt:
                    prompt = f"{style}. {prompt}"
                status = "done" if i < have else "pending"
                rows.append({
                    "title": title,
                    "prompt": prompt,
                    "tags": style,
                    "is_custom": "false",
                    "make_instrumental": instrumental,
                    "channel": cat,
                    "language": "en",
                    "status": status,
                    "suno_id": "",
                    "file_path": "",
                    "error": "",
                })
    return rows


def merge_status(rows: list[dict], prior: dict[tuple[str, str], dict]) -> list[dict]:
    for row in rows:
        key = (row["channel"], row["title"])
        old = prior.get(key)
        if not old:
            continue
        if old.get("status") in ("done", "running") and old.get("file_path"):
            row.update({k: old[k] for k in ("status", "suno_id", "file_path", "error") if old.get(k)})
            if row.get("status") == "running":
                row["status"] = "done"
        elif old.get("status") == "done" and not row.get("file_path"):
            # Keep inbox-index done only when no API record exists
            pass
        elif old.get("status") == "failed":
            row["error"] = old.get("error", "")
        elif old.get("status") == "running":
            row["status"] = "pending"
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=DEFAULT_CSV)
    ap.add_argument("--holiday", action="append", help="Limit to holiday key(s)")
    ap.add_argument("--refresh-counts", action="store_true", help="Re-scan inbox mp3 counts")
    args = ap.parse_args()

    prior = _load_existing(args.out) if args.out.is_file() else {}
    rows = build_rows(args.holiday)
    if not args.refresh_counts:
        rows = merge_status(rows, prior)
    else:
        # Force re-check done/pending from disk only
        pass

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        w.writeheader()
        w.writerows(rows)

    pending = sum(1 for r in rows if r["status"] == "pending")
    done = sum(1 for r in rows if r["status"] == "done")
    print(f"csv: {args.out}")
    print(f"rows: {len(rows)}  done: {done}  pending: {pending}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
