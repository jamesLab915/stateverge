#!/usr/bin/env python3
"""
Envato 清单下载器（v2）— 不用搜索爬虫，只下 manifest 里列出的 Elements 链接。

工作流:
  1. 从 curated + batch JSON 生成清单
  2. 单次浏览器会话按队列下载
  3. 已入库的 item_id 自动跳过

命令:
  python3 envato_dl.py manifest build --pack sleep_music
  python3 envato_dl.py status --pack sleep_music
  python3 envato_dl.py run --pack sleep_music
  python3 envato_dl.py run --manifest manifests/sleep_music_queue.json --limit 5

手动补链接: 编辑 manifests/sleep_music_queue.json，在 items 里加:
  {"item_id":"XXXXXXX","url":"https://elements.envato.com/slug-XXXXXXX",
   "title":"…","category":"sleep_spa","root":"music","source":"manual"}
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from envato_browser import run_download_queue
from envato_core import (
    SLEEP_MUSIC_CATEGORIES,
    TRACKER_CSV,
    count_category_files,
    ensure_dirs,
    load_config,
    log,
)
from envato_manifest import (
    build_and_save,
    load_manifest,
    manifest_path,
    merge_manifest_file,
    pending_items,
    save_manifest,
)
from envato_manifest import build_pack as _build_pack


def cmd_manifest_build(pack: str) -> int:
    ensure_dirs()
    build_and_save(pack)
    return 0


def cmd_status(pack: str) -> int:
    ensure_dirs()
    path = manifest_path(pack)
    if not path.exists():
        log(f"尚无清单，先运行: python3 envato_dl.py manifest build --pack {pack}")
        return 1

    data = load_manifest(path)
    pending = pending_items(data)
    log(f"清单 {pack}: 总计 {data.get('total', 0)} | 待下载 {len(pending)}")
    log(f"Tracker: {TRACKER_CSV}")

    if pack == "sleep_music":
        log("\n分类进度（config target / 本地文件数）:")
        _, categories = load_config()
        targets = {e["category"]: e["target"] for e in categories if e.get("root") == "music"}
        for cat in SLEEP_MUSIC_CATEGORIES:
            n = count_category_files(cat, "music")
            t = targets.get(cat, "?")
            log(f"  {cat:<22}  {n:>3} / {t}")

    if pending[:8]:
        log("\n下一批待下:")
        for item in pending[:8]:
            log(f"  • {item.get('title', '')[:40]:<40}  {item.get('item_id', '')}")
        if len(pending) > 8:
            log(f"  … 还有 {len(pending) - 8} 首")
    return 0


def cmd_run(pack: str | None, manifest: Path | None, limit: int | None, dry_run: bool) -> int:
    ensure_dirs()
    default_project, categories = load_config()
    project_by_category = {c["category"]: c.get("project", default_project) for c in categories}

    if manifest:
        data = load_manifest(manifest)
    elif pack:
        path = manifest_path(pack)
        if not path.exists():
            data = _build_pack(pack)
            save_manifest(data)
            log(f"已生成清单 → {path}")
        else:
            data = load_manifest(path)
    else:
        log("请指定 --pack 或 --manifest")
        return 1

    queue = pending_items(data)
    if dry_run:
        log(f"[dry-run] 将下载 {len(queue)} 首（limit={limit}）")
        for item in queue[:20]:
            log(f"  {item['category']:<20} {item['item_id']}  {item['url']}")
        return 0

    stats = run_download_queue(queue, project_by_category, limit=limit)
    log(f"\n完成: 新下 {stats['saved']} | 跳过 {stats['skipped']} | 失败 {stats['failed']}")
    return 0 if stats["failed"] == 0 or stats["saved"] > 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Envato manifest downloader (no search crawl)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_build = sub.add_parser("manifest", help="Manifest commands")
    p_build_sub = p_build.add_subparsers(dest="manifest_cmd", required=True)
    p_mb = p_build_sub.add_parser("build", help="Build queue JSON from curated + batches")
    p_mb.add_argument("--pack", required=True, choices=["sleep_music", "sleep_all"])
    p_mm = p_build_sub.add_parser("merge", help="Merge extra JSON items into pack queue")
    p_mm.add_argument("--pack", required=True, choices=["sleep_music", "sleep_all"])
    p_mm.add_argument("--file", type=Path, required=True)

    p_status = sub.add_parser("status", help="Show queue and library counts")
    p_status.add_argument("--pack", default="sleep_music")

    p_run = sub.add_parser("run", help="Download pending items (one browser session)")
    p_run.add_argument("--pack", default=None)
    p_run.add_argument("--manifest", type=Path, default=None)
    p_run.add_argument("--limit", type=int, default=None)
    p_run.add_argument("--dry-run", action="store_true")

    args = parser.parse_args()

    if args.cmd == "manifest" and args.manifest_cmd == "build":
        return cmd_manifest_build(args.pack)
    if args.cmd == "manifest" and args.manifest_cmd == "merge":
        ensure_dirs()
        merge_manifest_file(args.pack, args.file)
        return 0
    if args.cmd == "status":
        return cmd_status(args.pack)
    if args.cmd == "run":
        return cmd_run(args.pack, args.manifest, args.limit, args.dry_run)
    return 1


if __name__ == "__main__":
    sys.exit(main())
