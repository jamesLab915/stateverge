#!/bin/bash
# 单独下载 faith 鼓励试听（workspace 最新卡片在上）
set -euo pipefail
cd "$(dirname "$0")"

OUT="/Volumes/SV_BACKUP/suno/faith_encouragement_audition"
mkdir -p "$OUT"

EXISTING=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')

echo "目录: $OUT"
echo "已有: ${EXISTING} 首"
echo "策略: 每次 Suno 提交 2 首，隔一张取 1 首 → skip 0,2,4,6,8,10 共 6 段试听"
echo ""

# 6 段 prompt 各取 workspace 第 1 个变体（最新在上，隔一张取）
python3 suno_download_pending.py \
  --category faith_encouragement_audition \
  --library-root "$OUT" \
  --card-skips "0,2,4,6,8,10" \
  --no-prompt

FINAL=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
echo ""
echo "完成，目录共 ${FINAL} 首"
