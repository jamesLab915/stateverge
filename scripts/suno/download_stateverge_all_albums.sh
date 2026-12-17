#!/bin/bash
# StateVerge 5 专辑：前台浏览器页面下载（Suno 无法后台，需保持窗口可见）
# 在终端前台运行，下载过程中不要最小化 Chromium 窗口
set -euo pipefail
cd "$(dirname "$0")"

ROOT="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums"
mkdir -p "$ROOT"

# 提交顺序旧→新；workspace 最新在上
PLAN="fiona_sv_light_ahead:20:0,fiona_sv_grace_carries_you:20:20,james_sv_still_waters:20:40,james_sv_city_lights:20:60,james_sv_grace_carries_you:20:80"

echo "══════════════════════════════════════════════════════"
echo "  StateVerge 前台下载（100 首 · 5 专辑）"
echo "══════════════════════════════════════════════════════"
echo "根目录: $ROOT"
echo ""
echo "⚠️  请保持弹出的 Chromium 窗口在前台可见"
echo "    Suno /create → 右侧 Workspace 歌曲卡"
echo "    脚本会自动 ⋯ → Download → MP3"
echo ""
read -r -p "准备好后按 Enter 开始下载 … " _

python3 suno_download_pending.py \
  --library-root "$ROOT" \
  --plan "$PLAN"

echo ""
echo "各专辑进度:"
for d in fiona_sv_light_ahead fiona_sv_grace_carries_you james_sv_still_waters james_sv_city_lights james_sv_grace_carries_you; do
  n=$(find "$ROOT/$d" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
  echo "  $d: ${n}/20  →  $ROOT/$d"
done
