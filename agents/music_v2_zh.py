#!/usr/bin/env python3
"""StateVerge Music V2 — CLI for Chinese song/MV content generation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from agents.music_v2_zh.genres import GENRE_IDS, genre_as_dict  # noqa: E402
from agents.music_v2_zh.package import build_catalog, save_package  # noqa: E402
from agents.music_v2_zh.song_generator import generate_batch, generate_song_package, load_config  # noqa: E402


def cmd_gen_one(args: argparse.Namespace) -> int:
    pkg = generate_song_package(genre=args.genre, artist=args.artist, slot=args.slot)
    if args.save:
        path = save_package(pkg)
        pkg["saved_to"] = str(path)
    print(json.dumps(pkg, indent=2, ensure_ascii=False))
    return 0


def cmd_gen_batch(args: argparse.Namespace) -> int:
    pkgs = generate_batch(count=args.count, genre=args.genre, artist=args.artist, seed=args.seed)
    if args.save:
        for p in pkgs:
            p["saved_to"] = str(save_package(p))
    if args.catalog:
        catalog = build_catalog(pkgs)
        cat_path = Path(args.catalog)
        cat_path.parent.mkdir(parents=True, exist_ok=True)
        cat_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"catalog_written={cat_path} albums={len(catalog)}", flush=True)
    print(json.dumps(pkgs, indent=2, ensure_ascii=False))
    return 0


def cmd_list_genres(_: argparse.Namespace) -> int:
    print(json.dumps({g: genre_as_dict(g) for g in GENRE_IDS}, indent=2, ensure_ascii=False))
    return 0


def main() -> int:
    cfg = load_config()
    ap = argparse.ArgumentParser(description=f"{cfg.get('brand', 'StateVerge Music V2')} — 中文内容生成")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("gen-one", help="生成一首歌完整包")
    p1.add_argument("--genre", choices=GENRE_IDS, default=None)
    p1.add_argument("--artist", choices=("fiona_sv", "james_sv"), default=None)
    p1.add_argument("--slot", type=int, default=None)
    p1.add_argument("--save", action="store_true")
    p1.set_defaults(func=cmd_gen_one)

    p2 = sub.add_parser("gen-batch", help="批量生成歌曲包")
    p2.add_argument("--count", type=int, default=10)
    p2.add_argument("--genre", choices=GENRE_IDS, default=None, help="固定风格；默认随机")
    p2.add_argument("--artist", choices=("fiona_sv", "james_sv"), default=None)
    p2.add_argument("--seed", type=int, default=42)
    p2.add_argument("--save", action="store_true")
    p2.add_argument("--catalog", default="", help="写出 Suno catalog JSON 路径")
    p2.set_defaults(func=cmd_gen_batch)

    p3 = sub.add_parser("list-genres", help="列出支持风格与素材标签")
    p3.set_defaults(func=cmd_list_genres)

    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
