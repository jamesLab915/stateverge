#!/bin/bash
# 单独下载某张 StateVerge 专辑（workspace 已生成、批量下载失败时用）
# 用法: ./download_stateverge_album.sh james_sv_grace_carries_you [count]
set -euo pipefail
cd "$(dirname "$0")"

CATEGORY="${1:-}"
COUNT="${2:-20}"
if [ -z "$CATEGORY" ]; then
  echo "用法: $0 <album_category> [count=20]"
  exit 1
fi

OUT="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums/${CATEGORY}"
mkdir -p "$OUT"

EXISTING=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
NEED=$((COUNT - EXISTING))
if [ "$NEED" -le 0 ]; then
  echo "已有 ${EXISTING} 首，目标 ${COUNT} 首，无需下载。"
  exit 0
fi

echo "专辑: $CATEGORY"
echo "目录: $OUT"
echo "已有: ${EXISTING} 首  还需: ${NEED} 首"
echo ""

python3 suno_download_pending.py \
  --category "$CATEGORY" \
  --library-root "$OUT" \
  --count "$NEED" \
  --skip "$EXISTING" \
  --no-prompt
