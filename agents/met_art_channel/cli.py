"""CLI for the 名画 (Met art-explainer) channel."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import load_dotenv
from .pipeline import run_batch, run_one


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="main.py",
        description="StateVerge 名画频道：用大都会(The Met)等公共领域图片 + AI 解说生成视频。",
    )
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--artwork", help="单个画作名称（中文或英文），如 \"蒙娜丽莎\"")
    g.add_argument("--batch", type=Path, help="批量：每行一个画作名称的 txt 文件")
    ap.add_argument("--script-only", action="store_true", help="只生成解说脚本/图片/字幕，不调用 TTS、不渲染视频")
    ap.add_argument("--mode", choices=["long", "short"], default=None, help="long=12-15分钟正片(默认)，short=单图短片")
    ap.add_argument("--config", type=Path, default=None, help="自定义 config json 路径")
    args = ap.parse_args(argv)

    load_dotenv()

    if args.batch:
        results = run_batch(args.batch, script_only=bool(args.script_only), config_path=args.config, mode=args.mode)
        print(json.dumps(results, indent=2, ensure_ascii=False))
        return 0 if any(r.get("status") in ("ok", "script_only") for r in results) else 1

    res = run_one(args.artwork, script_only=bool(args.script_only), config_path=args.config, mode=args.mode)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res.get("status") in ("ok", "script_only") else 1


if __name__ == "__main__":
    raise SystemExit(main())
