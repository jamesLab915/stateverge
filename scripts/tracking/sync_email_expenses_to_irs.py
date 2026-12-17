#!/usr/bin/env python3
"""Promote rows from email_subscription_log.csv into irs_expense_log.csv.

Dedupes by (Date, Vendor, Amount). Does not invent amounts — only copies
parsed billing email rows that have a non-empty Amount.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from pathlib import Path

_PR = Path(__file__).resolve().parent
if str(_PR) not in sys.path:
    sys.path.insert(0, str(_PR))
from _paths import TRACK  # noqa: E402

EMAIL_CSV = TRACK / "email_subscription_log.csv"
IRS_CSV = TRACK / "irs_expense_log.csv"
STATE = TRACK / "irs" / ".email_expense_sync_state.json"

IRS_HEADER = [
    "Date",
    "Vendor",
    "Amount",
    "Currency",
    "Category",
    "Payment Method",
    "Project",
    "Tool/Asset",
    "Description",
    "Business Purpose",
    "Receipt Path",
    "Deductibility Notes",
    "Reviewed",
]


def _key(date: str, vendor: str, amount: str) -> str:
    raw = f"{date.strip()}|{vendor.strip().lower()}|{amount.strip()}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file() or path.stat().st_size == 0:
        return []
    with path.open("r", encoding="utf-8", newline="") as f:
        return [{k: (v or "") for k, v in row.items()} for row in csv.DictReader(f)]


def _existing_keys(rows: list[dict[str, str]]) -> set[str]:
    out: set[str] = set()
    for r in rows:
        amt = (r.get("Amount") or "").strip()
        if not amt:
            continue
        out.add(_key(r.get("Date") or "", r.get("Vendor") or "", amt))
    return out


def _guess_category(vendor: str, sub_name: str) -> str:
    t = f"{vendor} {sub_name}".lower()
    if any(x in t for x in ("domain", "hostinger", "namecheap", "cloudflare", "vercel", "neon")):
        return "Hosting / Domain"
    if any(x in t for x in ("apple", "macbook", "b&h", "best buy", "amazon")):
        return "Equipment"
    if any(x in t for x in ("lawyer", "legal", "northwest", "llc", "registered agent")):
        return "Legal / Formation"
    return "Software Subscription"


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync email subscription log → IRS expense CSV")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    email_rows = _read_csv(EMAIL_CSV)
    irs_rows = _read_csv(IRS_CSV)
    seen = _existing_keys(irs_rows)

    new_rows: list[dict[str, str]] = []
    for r in email_rows:
        amt = (r.get("Amount") or "").strip()
        if not amt:
            continue
        date = (r.get("Date") or "").strip()
        vendor = (r.get("Vendor") or "").strip() or "Unknown"
        k = _key(date, vendor, amt)
        if k in seen:
            continue
        seen.add(k)
        sub = (r.get("Subscription Name") or "").strip()
        period = (r.get("Billing Period") or "").strip()
        src = (r.get("Email Source") or "").strip()
        new_rows.append(
            {
                "Date": date,
                "Vendor": vendor,
                "Amount": amt,
                "Currency": (r.get("Currency") or "USD").strip() or "USD",
                "Category": _guess_category(vendor, sub),
                "Payment Method": "",
                "Project": "StateVerge",
                "Tool/Asset": sub[:80],
                "Description": sub or "Parsed from billing email",
                "Business Purpose": "StateVerge business tooling / operations (verify with CPA)",
                "Receipt Path": src,
                "Deductibility Notes": f"Auto-imported from email_subscription_log; period={period or 'n/a'}. Consult CPA.",
                "Reviewed": "No",
            }
        )

    if not new_rows:
        print("[sync_email_expenses] nothing_new")
        return 0

    if args.dry_run:
        for r in new_rows:
            print(f"[dry-run] {r['Date']} {r['Vendor']} {r['Amount']} {r['Currency']}")
        return 0

    IRS_CSV.parent.mkdir(parents=True, exist_ok=True)
    need_header = (not IRS_CSV.is_file()) or IRS_CSV.stat().st_size == 0
    with IRS_CSV.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=IRS_HEADER, extrasaction="ignore")
        if need_header:
            w.writeheader()
        for r in new_rows:
            w.writerow(r)
    print(f"[sync_email_expenses] appended={len(new_rows)} out={IRS_CSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
