#!/usr/bin/env python3
"""
快速视频去重：先按文件大小预筛，只对大小相同的文件做 MD5 验证。
大幅减少 MD5 计算量，几分钟内完成。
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
    log(f"=== 快速视频去重  [{mode}] ===\n")

    log("Step 1: 扫描文件列表（只读元数据，很快）…")
    all_files: list[Path] = []
    for drive in DRIVES:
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
        log(f"  {drive.name}: {len(found)} 个视频  ({size_gb:.1f} GB)")
        all_files.extend(found)

    log(f"总计: {len(all_files)} 个视频\n")

    log("Step 2: 按文件大小分组（找出大小相同的候选组）…")
    by_size: dict[int, list[Path]] = defaultdict(list)
    for f in all_files:
        by_size[f.stat().st_size].append(f)

    candidates = {sz: paths for sz, paths in by_size.items() if len(paths) >= 2}
    candidate_count = sum(len(v) for v in candidates.values())
    log(f"大小相同的候选文件: {candidate_count} 个（{len(candidates)} 组），只对这些做 MD5\n")

    log("Step 3: 对候选组做 MD5 验证…")
    duplicates: list[tuple[Path, Path]] = []
    total_size = 0
    done = 0

    for sz, paths in sorted(candidates.items(), key=lambda x: -x[0]):
        by_hash: dict[str, list[Path]] = defaultdict(list)
        for f in paths:
            done += 1
            if done % 20 == 0:
                log(f"  MD5 进度: {done}/{candidate_count}")
            try:
                h = file_md5(f)
                by_hash[h].append(f)
            except Exception as e:
                log(f"  读取失败: {f.name} — {e}")

        for h, hpaths in by_hash.items():
            if len(hpaths) < 2:
                continue
            sorted_paths = sorted(hpaths, key=lambda p: (drive_priority(p), str(p)))
            keep = sorted_paths[0]
            for to_del in sorted_paths[1:]:
                total_size += to_del.stat().st_size
                duplicates.append((keep, to_del))

    log(f"\n=== 扫描完成 ===")
    log(f"找到重复: {len(duplicates)} 对")
    log(f"可释放空间: {total_size / 1024**3:.2f} GB\n")

    if not duplicates:
        log("没有重复视频文件。")
        return

    log("=== 重复文件列表 ===")
    for i, (keep, to_del) in enumerate(duplicates, 1):
        size_gb = to_del.stat().st_size / 1024**3
        log(f"  [{i:03d}] 保留: {keep.relative_to(keep.anchor)}")
        log(f"         删除: {to_del.relative_to(to_del.anchor)}  ({size_gb:.2f} GB)")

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
            log(f"  删除: {to_del.name}  ({to_del.stat().st_size/1024**3:.2f} GB)" if to_del.exists() else f"  删除: {to_del.name}")
        except Exception as e:
            log(f"  失败: {to_del.name} — {e}")
            failed += 1

    log(f"\n=== 完成 ===")
    log(f"删除: {deleted}  失败: {failed}  释放: {total_size/1024**3:.2f} GB")


if __name__ == "__main__":
    main()
