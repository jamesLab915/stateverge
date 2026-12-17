#!/bin/bash
# StateVerge 品牌专辑：James-SV / Fiona-SV，单张专辑生成+下载（目标 20 首）
# 用法: ./generate_stateverge_album.sh james_sv_grace_carries_you
set -euo pipefail
cd "$(dirname "$0")"

CATEGORY="${1:-}"
if [ -z "$CATEGORY" ]; then
  echo "用法: $0 <album_category>"
  echo ""
  echo "专辑列表:"
  echo "  james_sv_grace_carries_you   — James-SV · Grace Carries You"
  echo "  james_sv_city_lights         — James-SV · City Lights of Faith"
  echo "  james_sv_still_waters        — James-SV · Still Waters"
  echo "  fiona_sv_grace_carries_you   — Fiona-SV · Grace Carries You"
  echo "  fiona_sv_light_ahead         — Fiona-SV · Light Ahead"
  exit 1
fi

ROOT="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums"
OUT="${ROOT}/${CATEGORY}"
mkdir -p "$OUT"

python3 build_stateverge_albums.py >/dev/null

EXISTING=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
echo "专辑: $CATEGORY"
echo "目录: $OUT"
echo "已有: ${EXISTING} 首  目标: 20 首"
echo "声线: James-SV / Fiona-SV（见 stateverge_vocal_albums.json）"
echo ""

python3 suno_batch_auto.py \
  --prompts-file stateverge_vocal_albums.json \
  --only-category "$CATEGORY" \
  --library-root "$OUT" \
  --no-wait-enter
