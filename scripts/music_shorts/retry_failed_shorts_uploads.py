#!/usr/bin/env python3
"""Re-upload Shorts that were encoded but failed upload (uploaded=false in ledger)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

import make_short as ms  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
LEDGER = REPO / "data" / "music_shorts" / "shorts_ledger.json"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--channel", default="", help="Filter e.g. music_zh (default: all)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not LEDGER.is_file():
        print(f"ERROR: ledger missing: {LEDGER}", file=sys.stderr)
        return 2

    led = json.loads(LEDGER.read_text(encoding="utf-8"))
    produced = led.get("produced") or {}
    pending = []
    for key, rec in produced.items():
        if not isinstance(rec, dict) or rec.get("uploaded"):
            continue
        ch = str(rec.get("channel") or "")
        if args.channel and ch != args.channel:
            continue
        out = Path(str(rec.get("out") or ""))
        if not out.is_file():
            print(f"SKIP {key}: missing file {out}", flush=True)
            continue
        pending.append((key, ch, rec))

    if not pending:
        print("No pending failed uploads.")
        return 0

    print(f"=== retry {len(pending)} failed Short uploads ===")
    ok = 0
    for key, ch, rec in sorted(pending, key=lambda x: x[2].get("publish_at") or ""):
        out = Path(rec["out"])
        title = str(rec.get("title") or out.stem)
        publish_at = str(rec.get("publish_at") or "")
        desc = f"{rec.get('caption', '')}\n\n{ms.CHANNELS[ch]['brand']}\n#Shorts"
        tags = ms.CHANNELS[ch]["tags"]
        print(f"\n--- {key}  publishAt={publish_at} ---", flush=True)
        if args.dry_run:
            print(f"DRY-RUN upload {out.name}", flush=True)
            ok += 1
            continue
        rc = ms.upload(ch, out, title, desc, tags, privacy="private", dry_run=False,
                       publish_at=publish_at or None)
        if rc == 0:
            rec["uploaded"] = True
            daily = led.setdefault("daily", {})
            day = publish_at[:10] if publish_at else ""
            if day:
                daily.setdefault(day, [])
                if key not in daily[day]:
                    daily[day].append(key)
            LEDGER.write_text(json.dumps(led, ensure_ascii=False, indent=2), encoding="utf-8")
            ok += 1
        else:
            print(f"WARN upload rc={rc} for {key}", file=sys.stderr)

    print(f"\n=== done: {ok}/{len(pending)} re-uploaded ===")
    return 0 if ok == len(pending) else 1


if __name__ == "__main__":
    raise SystemExit(main())
