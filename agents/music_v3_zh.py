#!/usr/bin/env python3
"""StateVerge Music V3 — full auto Chinese MV content generation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from agents.music_v3_zh.audio_root import resolve_zh_audio_root
from agents.music_v3_zh.catalog import write_catalog  # noqa: E402
from agents.music_v3_zh.constants import GENRES  # noqa: E402
from agents.music_v3_zh.generator import generate_batch, generate_unique_package, load_config  # noqa: E402


def cmd_gen_one(args: argparse.Namespace) -> int:
    pkg = generate_unique_package(genre=args.genre, base_seed=args.seed or 0)
    print(json.dumps(pkg, indent=2, ensure_ascii=False))
    return 0


def cmd_gen_batch(args: argparse.Namespace) -> int:
    pkgs = generate_batch(args.count, genre=args.genre, seed=args.seed, register=True)
    if args.catalog:
        write_catalog(Path(args.catalog), pkgs)
        print(f"catalog_written={args.catalog} songs={len(pkgs)}", flush=True)
    print(json.dumps(pkgs, indent=2, ensure_ascii=False))
    return 0


def cmd_build_300(args: argparse.Namespace) -> int:
    cfg = load_config()
    target = int(cfg.get("target_library_size") or 300)
    pkgs = generate_batch(target, seed=args.seed, register=True)
    cat_path = Path(str(cfg.get("catalog_json") or "scripts/suno/stateverge_music_v3_zh_catalog.json"))
    if not cat_path.is_absolute():
        cat_path = _REPO / cat_path
    write_catalog(cat_path, pkgs)
    cache = Path(str(cfg.get("cache_dir") or "/Volumes/SV_CACHE/stateverge_music_v3_zh_cache"))
    pkg_dir = cache / "packages"
    pkg_dir.mkdir(parents=True, exist_ok=True)
    for p in pkgs:
        safe = p.get("track_id") or p.get("title", "song")
        (pkg_dir / f"{safe}.json").write_text(json.dumps(p, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    audio_root = resolve_zh_audio_root()
    print(json.dumps({
        "ok": True,
        "target": target,
        "generated": len(pkgs),
        "catalog": str(cat_path),
        "packages_dir": str(pkg_dir),
        "audio_root": str(audio_root),
    }, indent=2, ensure_ascii=False))
    return 0


def main() -> int:
    cfg = load_config()
    ap = argparse.ArgumentParser(description=f"{cfg.get('brand', 'StateVerge Music V3')} — 中文全自动内容生成")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("gen-one", help="生成一首唯一歌曲包")
    p1.add_argument("--genre", choices=GENRES, default=None)
    p1.add_argument("--seed", type=int, default=None)
    p1.set_defaults(func=cmd_gen_one)

    p2 = sub.add_parser("gen-batch", help="批量生成唯一歌曲包")
    p2.add_argument("--count", type=int, default=10)
    p2.add_argument("--genre", choices=GENRES, default=None)
    p2.add_argument("--seed", type=int, default=42)
    p2.add_argument("--catalog", default="")
    p2.set_defaults(func=cmd_gen_batch)

    p3 = sub.add_parser("build-300", help="生成 300 首唯一中文曲库 + Suno catalog")
    p3.add_argument("--seed", type=int, default=20260612)
    p3.set_defaults(func=cmd_build_300)

    args = ap.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
