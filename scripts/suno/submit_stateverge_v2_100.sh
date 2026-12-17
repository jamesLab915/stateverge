#!/bin/bash
# StateVerge v2 — bulk submit 100 prompts (5 albums × 20), wait, no download.
set -euo pipefail
cd "$(dirname "$0")"

ROOT="/Volumes/SV_BACKUP/suno/stateverge_vocal_v2"
python3 build_stateverge_v2_batch.py

echo "模式: v2 批量提交（5 专辑 · 100 首 · 不下载）"
echo "成品根目录: $ROOT"
echo "提交顺序:"
echo "  1. james_sv_v2_grace_carries_you"
echo "  2. james_sv_v2_city_lights"
echo "  3. james_sv_v2_still_waters"
echo "  4. fiona_sv_v2_grace_carries_you"
echo "  5. fiona_sv_v2_light_ahead"
echo ""

python3 suno_batch_auto.py \
  --prompts-file stateverge_vocal_albums_v2.json \
  --library-root "$ROOT" \
  --bulk-submit \
  --no-wait-enter

echo ""
echo "✅ v2 prompts 已提交。生成完成后运行: ./download_stateverge_v2_all.sh"
