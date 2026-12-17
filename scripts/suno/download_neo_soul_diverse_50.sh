#!/bin/bash
# Neo Soul / Chill R&B 变体版 50 首 — 独立文件夹（与 v1 重复版分开）
set -euo pipefail
cd "$(dirname "$0")"

OUT="/Volumes/SV_BACKUP/suno/neo_soul_chill_rnb_diverse"
mkdir -p "$OUT"

EXISTING=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
NEED=$((50 - EXISTING))
SKIP="$EXISTING"

if (( NEED <= 0 )); then
  echo "已有 ${EXISTING} 首，无需下载。"
  exit 0
fi

echo "分类: neo_soul_chill_rnb_diverse"
echo "输出: $OUT"
echo "已有: ${EXISTING}  本次: ${NEED}  (skip=${SKIP})"
echo ""

python3 suno_download_pending.py \
  --category neo_soul_chill_rnb_diverse \
  --count "$NEED" \
  --skip "$SKIP" \
  --library-root "$OUT" \
  --no-prompt
