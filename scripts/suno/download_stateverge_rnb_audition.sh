#!/bin/zsh
# 愉快元素试听 · 前台下载
set -euo pipefail
cd "$(dirname "$0")"

OUT="/Volumes/SV_BACKUP/suno/stateverge_joy_audition"
mkdir -p "$OUT"

EXISTING=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
NEED=$((2 - EXISTING))

if [[ "$NEED" -le 0 ]]; then
  echo "已有 ${EXISTING} 首，试听完成。"
  exit 0
fi

echo "愉快元素试听下载：还需 ${NEED} 首"
echo "⚠️  保持 Suno /create Workspace 可见"
read -r "?按 Enter 开始 … "

python3 suno_download_pending.py \
  --category stateverge_joy_audition \
  --library-root "$OUT" \
  --count "$NEED" \
  --skip "$EXISTING"
