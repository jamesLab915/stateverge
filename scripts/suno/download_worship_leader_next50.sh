#!/usr/bin/zsh
# 第二批：在 Suno 生成 50 首 + 下载（已有 50 首时续到 100）
set -euo pipefail
cd "$(dirname "$0")"

OUT="/Volumes/SV_BACKUP/suno/worship_leader_atmosphere"
mkdir -p "$OUT"

EXISTING=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
echo "已有: ${EXISTING} 首  目标: 100 首"
echo "将打开 Suno：提交 prompt → 等待生成 → 鼠标下载"
echo ""

python3 suno_batch_auto.py \
  --only-category worship_leader_atmosphere \
  --library-root "$OUT" \
  --no-wait-enter
