#!/bin/zsh
# Generate + download 50 worship-leader instrumental tracks into a dedicated folder.
cd "$(dirname "$0")" || exit 1
OUT="/Volumes/SV_BACKUP/suno/worship_leader_atmosphere"
mkdir -p "$OUT"
echo "输出目录: $OUT"
echo "分类: worship_leader_atmosphere  目标: 50 首"
# 仅下载已生成的 50 首（不重新生成）：
#   ./download_worship_leader_50.sh

python3 suno_batch_auto.py \
  --only-category worship_leader_atmosphere \
  --library-root "$OUT"
echo ""
echo "完成。输出: $OUT"
read -r
