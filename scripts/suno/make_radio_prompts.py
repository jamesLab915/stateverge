#!/usr/bin/env python3
"""Build a Suno prompts JSON with custom album + target count."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from build_stateverge_albums import main as build_albums
from stateverge_radio_styles import load_brand

SCRIPT_DIR = Path(__file__).parent
DEFAULT_OUT = SCRIPT_DIR / "stateverge_vocal_albums.json"
TMP_OUT = SCRIPT_DIR / ".stateverge_radio_run.json"

ALBUM_MENU = [
    ("james_sv_grace_carries_you", "James-SV · Grace Carries You"),
    ("james_sv_city_lights", "James-SV · City Lights of Faith"),
    ("james_sv_still_waters", "James-SV · Still Waters"),
    ("fiona_sv_grace_carries_you", "Fiona-SV · Grace Carries You"),
    ("fiona_sv_light_ahead", "Fiona-SV · Light Ahead"),
]


def write_prompts(album: str, target: int, out: Path) -> list[str]:
    build_albums()
    entries = json.loads(DEFAULT_OUT.read_text(encoding="utf-8"))
    categories: list[str] = []
    selected: list[dict] = []
    for entry in entries:
        if album != "all" and entry["category"] != album:
            continue
        entry["target"] = target
        selected.append(entry)
        categories.append(entry["category"])
    entries = selected
    if not categories:
        raise SystemExit(f"未找到专辑: {album}")
    out.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return categories


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--album", default="", help="category name or 'all'")
    parser.add_argument("--target", type=int, default=0, help="songs per album")
    parser.add_argument("--out", type=Path, default=TMP_OUT)
    args = parser.parse_args()

    if not args.album or args.target <= 0:
        brand = load_brand()
        print("\n  StateVerge Radio — 选择专辑\n")
        for i, (cat, label) in enumerate(ALBUM_MENU, 1):
            print(f"    {i}. {label}")
        print(f"    6. 全部 5 张专辑")
        choice = input("\n专辑编号 [1-6]: ").strip()
        if choice == "6":
            args.album = "all"
        elif choice.isdigit() and 1 <= int(choice) <= 5:
            args.album = ALBUM_MENU[int(choice) - 1][0]
        else:
            raise SystemExit("无效选择")
        raw = input("每张专辑生成数量（首）: ").strip()
        if not raw.isdigit() or int(raw) <= 0:
            raise SystemExit("数量须为正整数")
        args.target = int(raw)

    cats = write_prompts(args.album, args.target, args.out)
    print(f"\n已写入: {args.out}")
    print(f"专辑: {', '.join(cats)}")
    print(f"目标: 每张 {args.target} 首")


if __name__ == "__main__":
    main()
