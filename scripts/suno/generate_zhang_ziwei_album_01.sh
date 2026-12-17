#!/bin/bash
# 张子维 Album 01《三时代纪》— 12 首锚点曲 Suno 生成+下载
# 用法: ./generate_zhang_ziwei_album_01.sh
set -euo pipefail
cd "$(dirname "$0")"

CATEGORY="zhang_ziwei_album_01_sanchongdaiji"
ROOT="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums"
OUT="${ROOT}/${CATEGORY}"

python3 build_zhang_ziwei_album_01.py

mkdir -p "$OUT"

EXISTING=$(find "$OUT" -maxdepth 1 -type f -iname "${CATEGORY}_*.mp3" ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
echo "专辑: 张子维 · 《三时代纪》"
echo "分类: $CATEGORY"
echo "目录: $OUT"
echo "已有: ${EXISTING} 首  目标: 12 首"
echo "声线: Ziwei Zhang brand male vocal"
echo ""

python3 suno_batch_auto.py \
  --prompts-file zhang_ziwei_album_01.json \
  --only-category "$CATEGORY" \
  --library-root "$OUT" \
  --no-wait-enter
