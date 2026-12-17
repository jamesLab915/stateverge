#!/usr/bin/zsh
# Neo Soul / Smooth R&B / Lo-Fi / Chill R&B — 50 首，独立文件夹
set -euo pipefail
cd "$(dirname "$0")"

OUT="/Volumes/SV_BACKUP/suno/neo_soul_chill_rnb"
mkdir -p "$OUT"

EXISTING=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
echo "分类: neo_soul_chill_rnb"
echo "输出: $OUT"
echo "已有: ${EXISTING} / 50 首"
echo ""

python3 suno_batch_auto.py \
  --only-category neo_soul_chill_rnb \
  --library-root "$OUT" \
  --no-wait-enter
