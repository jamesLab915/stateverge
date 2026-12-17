#!/usr/bin/env python3
"""Import billing .eml from the drop folder into subscription + IRS logs.

Drop folder (default):
  docs/tracking/irs/email_inbox/

After a successful parse, files are moved to:
  docs/tracking/irs/email_inbox/processed/
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

_PR = Path(__file__).resolve().parent
if str(_PR) not in sys.path:
    sys.path.insert(0, str(_PR))
from _paths import REPO_ROOT, TRACK  # noqa: E402

INBOX = TRACK / "irs" / "email_inbox"
PROCESSED = INBOX / "processed"
PARSER = _PR / "email_subscription_parser.py"
SYNC = _PR / "sync_email_expenses_to_irs.py"


def main() -> int:
    ap = argparse.ArgumentParser(description="Import .eml from irs/email_inbox drop folder")
    ap.add_argument("--inbox", type=Path, default=INBOX)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--keep", action="store_true", help="Do not move .eml after import")
    args = ap.parse_args()

    inbox = args.inbox.resolve()
    inbox.mkdir(parents=True, exist_ok=True)
    PROCESSED.mkdir(parents=True, exist_ok=True)

    emls = sorted(p for p in inbox.glob("*.eml") if p.is_file())
    if not emls:
        print(f"[import_billing_dropbox] no .eml in {inbox}")
        return 0

    print(f"[import_billing_dropbox] found={len(emls)} dir={inbox}")
    cmd = [sys.executable, str(PARSER), "--eml-dir", str(inbox)]
    if args.dry_run:
        cmd.append("--dry-run")
    r = subprocess.run(cmd, cwd=str(REPO_ROOT))
    if r.returncode != 0:
        print(f"[import_billing_dropbox] parser_exit={r.returncode}", file=sys.stderr)
        return r.returncode

    if not args.dry_run:
        sync = subprocess.run([sys.executable, str(SYNC)], cwd=str(REPO_ROOT))
        if sync.returncode != 0:
            print(f"[import_billing_dropbox] sync_exit={sync.returncode}", file=sys.stderr)
            return sync.returncode
        if not args.keep:
            for p in emls:
                dest = PROCESSED / p.name
                if dest.exists():
                    dest = PROCESSED / f"{p.stem}_{p.stat().st_mtime_ns}{p.suffix}"
                shutil.move(str(p), str(dest))
            print(f"[import_billing_dropbox] moved={len(emls)} -> {PROCESSED}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
