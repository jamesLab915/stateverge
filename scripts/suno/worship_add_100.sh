#!/bin/bash
# 敬拜 workship：在已有基础上再生成+下载 100 首（目标 200）
set -euo pipefail
cd "$(dirname "$0")"

OUT="/Volumes/SV_BACKUP/suno/worship_leader_atmosphere"
mkdir -p "$OUT"

EXISTING=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
echo "目录: $OUT"
echo "已有: ${EXISTING} 首  目标: 200 首"
echo "15 组敬拜变体 prompt 轮换"
echo ""

python3 suno_batch_auto.py \
  --only-category worship_leader_atmosphere \
  --library-root "$OUT" \
  --no-wait-enter
