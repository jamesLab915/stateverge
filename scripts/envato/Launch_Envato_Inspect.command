#!/bin/zsh
cd "$(dirname "$0")" || exit 1
echo "======================================"
echo "  Envato Inspect — StateVerge NYC"
echo "  登录一次后，inspect 会扫描下载按钮 DOM"
echo "======================================"
python3 envato_scraper.py --inspect
echo ""
echo "inspect 结束。可关闭此窗口。"
read -r
