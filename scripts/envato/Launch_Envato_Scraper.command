#!/bin/zsh
cd "$(dirname "$0")" || exit 1
echo "======================================"
echo "  Envato Scraper — StateVerge NYC"
echo "======================================"
echo "建议先试: python3 envato_scraper.py --category water_clean --limit 5"
echo ""
python3 envato_scraper.py "$@"
echo ""
echo "脚本已结束。可以关闭此窗口。"
read -r
