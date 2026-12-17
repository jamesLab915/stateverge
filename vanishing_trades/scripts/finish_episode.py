#!/usr/bin/env python3
"""成片已存在时，补跑 metadata + deliverables（跳过 fetch/compose）。"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import settings  # noqa: E402
from main import get_trades  # noqa: E402
from pipeline.deliver import bundle_episode  # noqa: E402
from pipeline.step3_script import load_script  # noqa: E402
from pipeline.step6_metadata import run as run_metadata  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="补跑 metadata + 成品打包")
    parser.add_argument("trade")
    parser.add_argument("lang", choices=["zh", "en"], default="zh", nargs="?")
    parser.add_argument("--force", action="store_true", help="强制重生成 metadata")
    args = parser.parse_args()

    trade_key = args.trade
    lang = args.lang or "zh"
    trades = get_trades()
    if trade_key not in trades:
        print(f"未知 trade: {trade_key}")
        return 1

    trade = trades[trade_key]
    script_path = settings.processed_dir_for(trade_key) / f"script_{lang}.json"
    if not script_path.exists():
        print(f"缺少脚本：{script_path}")
        return 1

    final = settings.final_video_path_for(trade_key, lang)
    legacy = settings.output_path_for(trade_key, lang)
    if not final.exists() and not legacy.exists():
        print(f"找不到成片：{final} 或 {legacy}")
        return 1

    meta = run_metadata(trade_key, script_path, lang, force=args.force)
    title = load_script(script_path).get("title", trade.get("name_zh", trade_key))
    print(f"metadata: {meta}")
    print(f"title: {title}")

    out = bundle_episode(trade_key, lang)
    print(f"deliverables: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
