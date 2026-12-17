#!/bin/bash
# 仅打开 Suno /create + Workspace，供手动页面下载
set -euo pipefail
cd "$(dirname "$0")"

echo "打开 Suno Workspace（手动下载模式）…"
echo "成品目录: /Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums/"
echo ""

python3 suno_download_pending.py --probe
