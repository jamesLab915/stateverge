#!/usr/bin/zsh
# 前台打开 Suno 页面，一首一首下载（可见浏览器，按 Enter 结束）
set -euo pipefail
cd "$(dirname "$0")"

OUT="/Volumes/SV_BACKUP/suno/worship_leader_atmosphere"
mkdir -p "$OUT"

EXISTING=$(find "$OUT" -maxdepth 1 -type f -iname '*.mp3' ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
NEED=$((50 - EXISTING))
SKIP="$EXISTING"

if (( NEED <= 0 )); then
  echo "已有 ${EXISTING} 首，无需下载。"
  exit 0
fi

echo "输出: $OUT"
echo "已有: ${EXISTING} 首  →  本次下载: ${NEED} 首  (skip=${SKIP})"
echo "将打开 Chromium，请勿关闭浏览器窗口。"
echo ""

python3 suno_download_pending.py \
  --category worship_leader_atmosphere \
  --count "$NEED" \
  --skip "$SKIP" \
  --library-root "$OUT"
