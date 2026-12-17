#!/bin/bash
# 信仰鼓励试听：3 男声 + 3 女声，同一歌词，各生成 1 首
set -euo pipefail
cd "$(dirname "$0")"

OUT="/Volumes/SV_BACKUP/suno/faith_encouragement_audition"
mkdir -p "$OUT"

echo "目录: $OUT"
echo "任务: 6 首试听（男声 healing / city night / ocean + 女声各一）"
echo "歌词: Grace will carry you / One more mile"
echo ""

python3 suno_batch_auto.py \
  --prompts-file faith_encouragement_audition.json \
  --library-root "$OUT" \
  --no-wait-enter
