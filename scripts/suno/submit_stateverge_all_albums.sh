#!/bin/bash
# StateVerge 5 专辑 × 20 首：一次性提交全部 prompt，统一等待生成（不下载）
set -euo pipefail
cd "$(dirname "$0")"

ROOT="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums"
mkdir -p "$ROOT"

python3 build_stateverge_albums.py

echo "模式: 批量提交（5 专辑 · 100 首 · 不下载）"
echo "提交顺序（旧→新）:"
echo "  1. james_sv_grace_carries_you"
echo "  2. james_sv_city_lights"
echo "  3. james_sv_still_waters"
echo "  4. fiona_sv_grace_carries_you"
echo "  5. fiona_sv_light_ahead"
echo "成品根目录: $ROOT"
echo ""

python3 suno_batch_auto.py \
  --prompts-file stateverge_vocal_albums.json \
  --library-root "$ROOT" \
  --bulk-submit \
  --no-wait-enter

echo ""
echo "✅ 全部 prompt 已提交并等待完成。请运行 download_stateverge_all_albums.sh 统一下载。"
