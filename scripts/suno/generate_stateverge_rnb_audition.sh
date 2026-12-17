#!/bin/zsh
# 圣经诗歌基调 + 愉快元素试听：James-SV + Fiona-SV 各 1 首
set -euo pipefail
cd "$(dirname "$0")"

OUT="/Volumes/SV_BACKUP/suno/stateverge_joy_audition"
mkdir -p "$OUT"

echo "StateVerge 试听 · 圣经诗歌基调 + 愉快元素"
echo "James-SV + Fiona-SV 各 1 首（基本风格不变）"
echo "目录: $OUT"
echo "⚠️  保持 Chromium 可见"
read -r "?按 Enter 开始 … "

python3 suno_batch_auto.py \
  --prompts-file stateverge_rnb_audition.json \
  --library-root "$OUT" \
  --no-wait-enter
