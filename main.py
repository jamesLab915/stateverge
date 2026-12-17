#!/usr/bin/env python3
"""StateVerge 名画频道 — 用大都会(The Met) API 抓图 + AI 解说做视频。

用法：
    # 只生成脚本/图片/字幕，先审脚本质量
    python main.py --artwork "蒙娜丽莎" --script-only

    # 确认脚本质量后跑完整流程（脚本 -> 配音 -> 渲染视频）
    python main.py --artwork "蒙娜丽莎"

    # 批量生产（artworks.txt 每行一个画作名）
    python main.py --batch artworks.txt

成品输出在 output/met_art_channel/published/<slug>/，
中间文件（原图、音频、字幕帧）在 data/met_art_channel/work/<slug>/。

依赖：.venv（requests, Pillow）、ffmpeg；.env 中的 OPENAI_API_KEY 与 ELEVENLABS_* 。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from agents.met_art_channel.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
