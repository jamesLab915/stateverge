#!/usr/bin/env python3
"""Upload raw Short mp4s left on disk after a failed token (parse scheduler log)."""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import raw_shorts as rs  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
DEFAULT_LOG = Path.home() / "StateVerge_Control_Center" / "logs" / "raw_shorts_scheduler.log"
OUT_DIR = Path("/Volumes/Stateverge/VIDEO_LIBRARY/sv_cache/raw_shorts_deliverables")

_SLOT = re.compile(
    r"--- \[(?P<ch>\w+)\] .+ -> publishAt=(?P<when>[\d\-T:Z]+) ---"
)
_SHORT_OK = re.compile(r"^SHORT_OK (?P<path>.+\.mp4)\s*$")


def _parse_log(log_path: Path) -> list[dict]:
    pending_when = ""
    pending_ch = ""
    items: list[dict] = []
    for line in log_path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = _SLOT.search(line)
        if m:
            pending_ch = m.group("ch")
            pending_when = m.group("when")
            continue
        m2 = _SHORT_OK.match(line.strip())
        if m2 and pending_when and pending_ch:
            items.append({
                "channel": pending_ch,
                "publish_at": pending_when,
                "out": m2.group("path").strip(),
            })
            pending_when = ""
            pending_ch = ""
    return items


def _title_from_path(out: Path, channel: str) -> str:
    stem = out.stem
    if stem.startswith("raw_sleep_"):
        body = stem[len("raw_sleep_"):]
        # strip timestamp suffix _YYYYMMDD_HHMMSS_ffffff
        parts = body.rsplit("_", 3)
        if len(parts) >= 4 and parts[-3].isdigit() and len(parts[-3]) == 8:
            body = "_".join(parts[:-3])
        human = body.replace("_", " ").strip()
        if human.endswith(".mp3") or human.endswith(".wav"):
            human = Path(human).stem
        human = human.replace("worship leader atmosphere ", "").strip()
        if human.isdigit() or (human and human.split()[0].isdigit()):
            pass
        else:
            human = human.title()
    else:
        human = stem.replace("raw_sleep_", "").rsplit("_", 3)[0].replace("_", " ")
    brand = rs.RAW_CHANNELS[channel]["brand"]
    title = f"{human} | {brand} #Shorts"
    return title[:100] if len(title) > 100 else title


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--log", type=Path, default=DEFAULT_LOG)
    ap.add_argument("--channel", default="sleep")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not args.log.is_file():
        print(f"ERROR: log missing: {args.log}", file=sys.stderr)
        return 2

    led = rs.load_ledger()
    uploaded_paths = set()
    for e in led.get("produced") or []:
        if isinstance(e, dict) and e.get("out"):
            uploaded_paths.add(str(Path(e["out"]).resolve()))

    pending = []
    for item in _parse_log(args.log):
        if item["channel"] != args.channel:
            continue
        out = Path(item["out"]).expanduser().resolve()
        if not out.is_file():
            continue
        if str(out) in uploaded_paths:
            continue
        pending.append({**item, "out": str(out)})

    if not pending:
        print("No orphan raw Short files to upload.")
        return 0

    print(f"=== retry {len(pending)} raw Short uploads ({args.channel}) ===")
    ok = 0
    for item in pending:
        out = Path(item["out"])
        ch = item["channel"]
        when = item["publish_at"]
        title = _title_from_path(out, ch)
        quote = ""  # description fallback
        desc = f"{quote}\n\n{rs.RAW_CHANNELS[ch]['brand']}\n#Shorts".strip()
        tags = rs.RAW_CHANNELS[ch]["tags"]
        print(f"\n--- {out.name}  publishAt={when} ---", flush=True)
        if args.dry_run:
            print(f"DRY-RUN {title}", flush=True)
            ok += 1
            continue
        rc = rs.upload(ch, out, title, desc, tags, when, dry_run=False)
        if rc == 0:
            led.setdefault("produced", []).append({
                "channel": ch,
                "out": str(out),
                "title": title,
                "quote": quote,
                "publish_at": when,
                "uploaded": True,
                "built_at": datetime.now(timezone.utc).isoformat(),
            })
            rs.save_ledger(led)
            try:
                out.unlink(missing_ok=True)
                print(f"deleted local: {out.name}")
            except OSError as exc:
                print(f"WARN delete failed: {exc}", file=sys.stderr)
            ok += 1
        else:
            print(f"WARN upload rc={rc}", file=sys.stderr)

    print(f"\n=== done: {ok}/{len(pending)} re-uploaded ===")
    return 0 if ok == len(pending) else 1


if __name__ == "__main__":
    raise SystemExit(main())
