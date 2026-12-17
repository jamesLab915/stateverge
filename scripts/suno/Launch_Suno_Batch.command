#!/bin/zsh
# Double-click this file in Finder to run the Suno batch automation.
cd "$(dirname "$0")" || exit 1
echo "=============================="
echo "  Suno Batch Auto — StateVerge"
echo "=============================="
python3 suno_batch_auto.py
echo ""
echo "脚本已结束。可以关闭此窗口。"
read -r
