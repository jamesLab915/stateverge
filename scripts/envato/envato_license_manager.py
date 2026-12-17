#!/usr/bin/env python3
"""
Envato License Manager – StateVerge NYC
Manages license tracking, video assignments, and Content ID dispute info.

Commands:
  python3 envato_license_manager.py list                       # all downloaded items
  python3 envato_license_manager.py list --category sleep_spa  # filter by category
  python3 envato_license_manager.py assign <filename> <youtube_url>
  python3 envato_license_manager.py contentid <filename>       # dispute info for a file
  python3 envato_license_manager.py report                     # full library report
  python3 envato_license_manager.py missing-license            # items without license PDF
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from datetime import datetime
from pathlib import Path

# ── Paths ─────────────────────────────────────────────────────────────────────
AUDIO_ROOT   = Path("/Volumes/SV_TRANSFER/04_AUDIO")
MUSIC_ROOT   = Path("/Volumes/SV_CACHE/04_AUDIO/envato_music")
SFX_ROOT     = AUDIO_ROOT / "envato_sfx"
LICENSES_DIR = AUDIO_ROOT / "envato_licenses"
LOGS_DIR     = AUDIO_ROOT / "envato_download_logs"
TRACKER_CSV  = LOGS_DIR / "envato_download_tracker.csv"
CONFIG_FILE  = Path(__file__).parent / "envato_config.json"

AUDIO_EXTS   = {".mp3", ".wav", ".m4a", ".flac", ".aac", ".aiff", ".aif"}

ENVATO_LICENSE_PAGE = "https://app.envato.com/licenses"
ENVATO_CLAIM_CLEAR  = "https://app.envato.com"   # View Claim Clear on item detail page

# ── CSV helpers ────────────────────────────────────────────────────────────────
def read_tracker() -> list[dict]:
    if not TRACKER_CSV.exists():
        return []
    with TRACKER_CSV.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))

def write_tracker(rows: list[dict]):
    if not rows:
        return
    with TRACKER_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

def find_row(rows: list[dict], filename: str) -> int | None:
    fn = Path(filename).name
    for i, r in enumerate(rows):
        for key in ("local_filename", "new_filename"):
            if Path(r.get(key, "")).name == fn:
                return i
    return None

# ── Count helpers ──────────────────────────────────────────────────────────────
def count_files_in(folder: Path) -> int:
    if not folder.exists():
        return 0
    return sum(1 for f in folder.iterdir()
               if f.is_file() and f.suffix.lower() in AUDIO_EXTS)

# ── Commands ───────────────────────────────────────────────────────────────────
def cmd_list(category: str | None, show_all: bool):
    rows = read_tracker()
    if category:
        rows = [r for r in rows if r.get("category") == category]
    if not rows:
        print("（无记录）")
        return

    print(f"\n{'#':<5} {'category':<20} {'item_title':<40} {'used_in_video':<30} {'cid'}")
    print("─" * 110)
    for i, r in enumerate(rows, 1):
        title  = (r.get("item_title") or "")[:38]
        video  = (r.get("used_in_video") or "—")[:28]
        cid    = r.get("content_id_status") or "pending"
        cat    = r.get("category") or ""
        print(f"{i:<5} {cat:<20} {title:<40} {video:<30} {cid}")
    print(f"\n总计: {len(rows)} 首")


def cmd_assign(filename: str, youtube_url: str):
    rows = read_tracker()
    idx  = find_row(rows, filename)
    if idx is None:
        print(f"❌  找不到 '{filename}' 的记录。请先确认文件名正确。")
        sys.exit(1)
    rows[idx]["used_in_video"]    = youtube_url
    rows[idx]["content_id_status"] = "licensed"
    write_tracker(rows)
    print(f"✅  已绑定:")
    print(f"   文件:  {rows[idx]['local_filename']}")
    print(f"   视频:  {youtube_url}")
    print(f"   CID:   licensed")


def cmd_contentid(filename: str):
    rows = read_tracker()
    idx  = find_row(rows, filename)
    if idx is None:
        print(f"❌  找不到 '{filename}'。")
        sys.exit(1)
    r = rows[idx]
    print(f"\n{'═'*60}")
    print(f"  Content ID 申诉信息 — {r.get('local_filename','')}")
    print(f"{'═'*60}")
    print(f"  素材名称:    {r.get('item_title','')}")
    print(f"  Envato ID:   {r.get('item_id','')}")
    print(f"  来源 URL:    {r.get('item_url','')}")
    print(f"  下载日期:    {r.get('download_date','')}")
    print(f"  项目名称:    {r.get('project_name','StateVerge NYC')}")
    print(f"  License PDF: {r.get('license_file','（未找到）')}")
    print(f"  使用视频:    {r.get('used_in_video','—')}")
    print()
    lf = r.get("license_file", "")
    if lf and Path(lf).exists():
        print(f"  ✅  License 文件存在: {Path(lf).name}")
    else:
        print(f"  ⚠️  License PDF 未找到。请到 Envato 补下载：")
        print(f"     {ENVATO_LICENSE_PAGE}")
    print()
    print("  YouTube 申诉步骤:")
    print("  1. YouTube Studio → 版权 → 找到被申诉视频")
    print("  2. 点击「申诉」→ 「我拥有此内容的许可证」")
    print("  3. 填写：")
    print(f"     授权方:  Envato Elements")
    print(f"     项目:    {r.get('project_name','StateVerge NYC')}")
    print(f"     许可证:  Envato Elements Standard License (Annual Subscription)")
    print(f"     素材ID:  {r.get('item_id','')}")
    print(f"     附件:    上传 license PDF（见上方路径）")
    print()
    print(f"  Envato Claim Clear: {ENVATO_CLAIM_CLEAR}")
    print(f"{'═'*60}\n")


def cmd_report():
    raw_config   = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    categories   = raw_config.get("categories", [])
    project_name = raw_config.get("_project", {}).get("name", "StateVerge NYC")
    rows         = read_tracker()

    print(f"\n{'═'*64}")
    print(f"  StateVerge Envato Audio Library Report")
    print(f"  Project: {project_name}")
    print(f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"{'═'*64}")

    total_files = 0
    total_target = 0
    licensed_count = 0
    no_license_pdf = 0

    print(f"\n  {'Category':<22} {'On Disk':>8} {'Target':>7} {'In CSV':>7} {'Licensed':>9}")
    print(f"  {'─'*22} {'─'*8} {'─'*7} {'─'*7} {'─'*9}")

    for e in categories:
        cat   = e["category"]
        root  = e.get("root", "sfx")
        tgt   = e["target"]
        base  = MUSIC_ROOT if root == "music" else SFX_ROOT
        on_disk = count_files_in(base / cat)
        in_csv  = sum(1 for r in rows if r.get("category") == cat)
        lic     = sum(1 for r in rows
                      if r.get("category") == cat
                      and r.get("used_in_video"))
        bar = "█" * (on_disk * 15 // max(tgt, 1))
        bar = bar[:15].ljust(15, "░")
        print(f"  {cat:<22} {on_disk:>8} {tgt:>7} {in_csv:>7} {lic:>9}   [{bar}]")
        total_files  += on_disk
        total_target += tgt
        licensed_count += lic

    for r in rows:
        lf = r.get("license_file", "")
        if not lf or not Path(lf).exists():
            no_license_pdf += 1

    print(f"\n  总文件数:   {total_files} / {total_target}")
    print(f"  已绑定视频: {licensed_count}")
    print(f"  缺 PDF:     {no_license_pdf}")

    cid_issues = [r for r in rows
                  if r.get("content_id_status") not in ("licensed", "pending", "")]
    if cid_issues:
        print(f"\n  ⚠️  Content ID 问题 ({len(cid_issues)}):")
        for r in cid_issues:
            print(f"     {r.get('local_filename','')}  →  {r.get('content_id_status','')}")

    print(f"\n  Tracker: {TRACKER_CSV}")
    print(f"  Licenses: {LICENSES_DIR}")
    print(f"{'═'*64}\n")


def cmd_missing_license():
    rows = read_tracker()
    missing = [r for r in rows
               if not r.get("license_file") or not Path(r["license_file"]).exists()]
    if not missing:
        print("✅  所有已下载素材都有 license PDF。")
        return
    print(f"\n⚠️  {len(missing)} 首缺少 license PDF：\n")
    print(f"{'#':<5} {'category':<20} {'item_title':<40} {'item_url'}")
    print("─" * 110)
    for i, r in enumerate(missing, 1):
        title = (r.get("item_title") or "")[:38]
        cat   = r.get("category") or ""
        url   = r.get("item_url") or ""
        print(f"{i:<5} {cat:<20} {title:<40} {url}")
    print(f"\n请到 {ENVATO_LICENSE_PAGE} 补充下载。")


def cmd_set_cid(filename: str, status: str):
    """Mark content_id_status for a file (e.g. 'claimed', 'disputed', 'cleared')."""
    rows = read_tracker()
    idx  = find_row(rows, filename)
    if idx is None:
        print(f"❌  找不到 '{filename}'。")
        sys.exit(1)
    rows[idx]["content_id_status"] = status
    write_tracker(rows)
    print(f"✅  {rows[idx]['local_filename']}  →  content_id_status = {status}")


# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="StateVerge Envato License Manager",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Commands:
  list                              全部素材列表
  list --category sleep_spa         按分类筛选
  assign <filename> <youtube_url>   绑定视频 URL
  contentid <filename>              Content ID 申诉向导
  set-cid <filename> <status>       设置 CID 状态 (claimed/disputed/cleared)
  report                            完整库报告
  missing-license                   列出缺 PDF 的素材
""")
    sub = parser.add_subparsers(dest="cmd")

    p_list = sub.add_parser("list")
    p_list.add_argument("--category", default=None)
    p_list.add_argument("--all", action="store_true", dest="show_all")

    p_assign = sub.add_parser("assign")
    p_assign.add_argument("filename")
    p_assign.add_argument("youtube_url")

    p_cid = sub.add_parser("contentid")
    p_cid.add_argument("filename")

    p_set = sub.add_parser("set-cid")
    p_set.add_argument("filename")
    p_set.add_argument("status",
                       choices=["pending", "licensed", "claimed",
                                "disputed", "cleared", "ignored"])

    sub.add_parser("report")
    sub.add_parser("missing-license")

    args = parser.parse_args()

    if args.cmd == "list":
        cmd_list(args.category, getattr(args, "show_all", False))
    elif args.cmd == "assign":
        cmd_assign(args.filename, args.youtube_url)
    elif args.cmd == "contentid":
        cmd_contentid(args.filename)
    elif args.cmd == "set-cid":
        cmd_set_cid(args.filename, args.status)
    elif args.cmd == "report":
        cmd_report()
    elif args.cmd == "missing-license":
        cmd_missing_license()
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
