#!/usr/bin/env python3
"""
全盘视频去重：扫描 SV_TRANSFER + SV_CACHE，按 MD5 找重复文件。

策略：
  - 优先保留 SV_TRANSFER 里的文件
  - SV_CACHE 里与 SV_TRANSFER 重复的 → 删除
  - 同一盘内重复 → 保留第一个，删其余
  - 默认干运行，加 --delete 真正删除
"""
from __future__ import annotations
import argparse
import hashlib
from collections import defaultdict
from datetime import datetime
from pathlib import Path

DRIVES = [
    Path("/Volumes/SV_TRANSFER"),
    Path("/Volumes/SV_CACHE"),
]
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".m4v", ".wmv", ".flv", ".webm"}


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def file_md5(path: Path, buf: int = 1048576) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        while chunk := f.read(buf):
            h.update(chunk)
    return h.hexdigest()


def collect_video(drives: list[Path]) -> list[Path]:
    files = []
    for drive in drives:
        if not drive.exists():
            log(f"  跳过（未挂载）: {drive}")
            continue
        found = sorted(
            f for f in drive.rglob("*")
            if f.is_file()
            and f.suffix.lower() in VIDEO_EXTS
            and not f.name.startswith("._")
        )
        size_gb = sum(f.stat().st_size for f in found) / 1024**3
        log(f"  {drive.name}: {len(found)} 个视频文件  ({size_gb:.1f} GB)")
        files.extend(found)
    return files


def drive_priority(path: Path) -> int:
    s = str(path)
    if "SV_TRANSFER" in s:
        return 0
    if "SV_CACHE" in s:
        return 1
    return 2


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--delete", action="store_true")
    args = parser.parse_args()

    mode = "删除模式" if args.delete else "干运行（仅报告，不删除）"
    log(f"=== 全盘视频去重  [{mode}] ===\n")

    log("扫描文件列表…")
    all_files = collect_video(DRIVES)
    total_gb = sum(f.stat().st_size for f in all_files) / 1024**3
    log(f"总计: {len(all_files)} 个视频文件  ({total_gb:.1f} GB)\n")

    log("计算 MD5（视频文件较大，需要较长时间）…")
    by_hash: dict[str, list[Path]] = defaultdict(list)
    errors = 0
    for i, f in enumerate(all_files, 1):
        if i % 50 == 0:
            log(f"  进度: {i}/{len(all_files)}  ({f.parent.name}/)")
        try:
            h = file_md5(f)
            by_hash[h].append(f)
        except Exception as e:
            log(f"  读取失败: {f.name} — {e}")
            errors += 1

    duplicates: list[tuple[Path, Path]] = []
    total_size = 0

    for h, paths in by_hash.items():
        if len(paths) < 2:
            continue
        sorted_paths = sorted(paths, key=lambda p: (drive_priority(p), str(p)))
        keep = sorted_paths[0]
        for to_del in sorted_paths[1:]:
            size = to_del.stat().st_size
            total_size += size
            duplicates.append((keep, to_del))

    log(f"\n=== 扫描完成 ===")
    log(f"找到重复: {len(duplicates)} 对")
    log(f"可释放空间: {total_size / 1024**3:.2f} GB\n")

    if not duplicates:
        log("没有重复视频文件。")
        return

    log("=== 重复文件列表（前30对）===")
    for i, (keep, to_del) in enumerate(duplicates[:30], 1):
        size_gb = to_del.stat().st_size / 1024**3
        log(f"  [{i:03d}] 保留: {keep.relative_to(keep.anchor)}")
        log(f"         删除: {to_del.relative_to(to_del.anchor)}  ({size_gb:.2f} GB)")

    if len(duplicates) > 30:
        log(f"  … 还有 {len(duplicates)-30} 对")

    if not args.delete:
        log(f"\n【干运行】未删除任何文件。")
        log(f"确认后运行:  python3 {__file__} --delete")
        return

    log(f"\n开始删除 {len(duplicates)} 个重复视频…")
    deleted = failed = 0
    for keep, to_del in duplicates:
        try:
            to_del.unlink()
            deleted += 1
            log(f"  删除: {to_del.name}")
        except Exception as e:
            log(f"  失败: {to_del.name} — {e}")
            failed += 1

    log(f"\n=== 完成 ===")
    log(f"删除: {deleted}  失败: {failed}  释放: {total_size/1024**3:.2f} GB")


if __name__ == "__main__":
    main()
