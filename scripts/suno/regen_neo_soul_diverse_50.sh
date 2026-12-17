#!/bin/bash
# 变体版 Neo Soul：生成 + 下载 50 首 → 独立文件夹 neo_soul_chill_rnb_diverse
set -euo pipefail
cd "$(dirname "$0")"

OUT="/Volumes/SV_BACKUP/suno/neo_soul_chill_rnb_diverse"
mkdir -p "$OUT"

echo "输出: $OUT"
echo "15 组不同 prompt 轮换（BPM/乐器/氛围各异）"
echo "旧版重复 50 首保留在: neo_soul_chill_rnb_v1_same_prompt_20250605"
echo ""

python3 suno_batch_auto.py \
  --only-category neo_soul_chill_rnb_diverse \
  --library-root "$OUT" \
  --no-wait-enter
