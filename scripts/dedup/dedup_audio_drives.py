#!/usr/bin/env python3
"""
全盘音频去重：扫描 SV_TRANSFER + SV_CACHE，按 MD5 找重复文件。

策略：
  - 优先保留 SV_TRANSFER 里的文件（主盘）
  - SV_CACHE 里与 SV_TRANSFER 重复的 → 删除
  - 同一盘内的重复 → 保留第一个找到的，删其余
  - 干运行模式（默认）：只报告，不删除
  - 加 --delete 才真正删除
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
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".aac", ".aiff", ".aif"}


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def file_md5(path: Path, buf: int = 131072) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        while chunk := f.read(buf):
            h.update(chunk)
    return h.hexdigest()


def collect_audio(drives: list[Path]) -> list[Path]:
    files = []
    for drive in drives:
        if not drive.exists():
            log(f"  跳过（未挂载）: {drive}")
            continue
        found = sorted(
            f for f in drive.rglob("*")
            if f.is_file()
            and f.suffix.lower() in AUDIO_EXTS
            and not f.name.startswith("._")
        )
        log(f"  {drive.name}: {len(found)} 个音频文件")
        files.extend(found)
    return files


def drive_priority(path: Path) -> int:
    """数字越小越优先保留。SV_TRANSFER=0, SV_CACHE=1"""
    s = str(path)
    if "SV_TRANSFER" in s:
        return 0
    if "SV_CACHE" in s:
        return 1
    return 2


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--delete", action="store_true", help="真正删除重复文件（默认只报告）")
    args = parser.parse_args()

    mode = "删除模式" if args.delete else "干运行（仅报告，不删除）"
    log(f"=== 全盘音频去重  [{mode}] ===\n")

    log("扫描文件列表…")
    all_files = collect_audio(DRIVES)
    log(f"总计: {len(all_files)} 个音频文件\n")

    log("计算 MD5（可能需要几分钟）…")
    by_hash: dict[str, list[Path]] = defaultdict(list)
    errors = 0
    for i, f in enumerate(all_files, 1):
        if i % 500 == 0:
            log(f"  进度: {i}/{len(all_files)}")
        try:
            h = file_md5(f)
            by_hash[h].append(f)
        except Exception as e:
            log(f"  读取失败: {f.name} — {e}")
            errors += 1

    # 找重复
    duplicates: list[tuple[Path, Path]] = []  # (keep, delete)
    total_size = 0

    for h, paths in by_hash.items():
        if len(paths) < 2:
            continue
        # 按优先级排序：SV_TRANSFER 优先，其次文件名字母序
        sorted_paths = sorted(paths, key=lambda p: (drive_priority(p), str(p)))
        keep = sorted_paths[0]
        for to_del in sorted_paths[1:]:
            size = to_del.stat().st_size
            total_size += size
            duplicates.append((keep, to_del))

    log(f"\n=== 扫描完成 ===")
    log(f"找到重复组: {len(duplicates)} 对")
    log(f"可释放空间: {total_size / 1024**3:.2f} GB\n")

    if not duplicates:
        log("没有重复文件，无需操作。")
        return

    log("=== 重复文件列表（前50对）===")
    for i, (keep, to_del) in enumerate(duplicates[:50], 1):
        size_mb = to_del.stat().st_size / 1024**2
        log(f"  [{i:03d}] 保留: {keep.relative_to(keep.anchor)}")
        log(f"         删除: {to_del.relative_to(to_del.anchor)}  ({size_mb:.1f} MB)")

    if len(duplicates) > 50:
        log(f"  … 还有 {len(duplicates)-50} 对（运行时全部处理）")

    if not args.delete:
        log(f"\n【干运行】未删除任何文件。")
        log(f"确认无误后运行:  python3 {__file__} --delete")
        return

    # 真正删除
    log(f"\n开始删除 {len(duplicates)} 个重复文件…")
    deleted = 0
    failed = 0
    for keep, to_del in duplicates:
        try:
            to_del.unlink()
            deleted += 1
        except Exception as e:
            log(f"  删除失败: {to_del.name} — {e}")
            failed += 1

    log(f"\n=== 完成 ===")
    log(f"删除: {deleted}  失败: {failed}  释放: {total_size/1024**3:.2f} GB")


if __name__ == "__main__":
    main()
