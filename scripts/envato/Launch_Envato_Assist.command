#!/bin/zsh
cd "$(dirname "$0")" || exit 1
echo "======================================"
echo "  Envato Assist — 手动下载 + 自动归档"
echo "======================================"
echo ""
echo "推荐: python3 envato_assist.py session --category water_clean"
echo ""
python3 envato_assist.py session --category water_clean
echo ""
read -r
