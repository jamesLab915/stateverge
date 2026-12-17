#!/bin/bash
# StateVerge v2 — single album generate + download (target 20).
# Usage: ./generate_stateverge_v2_album.sh james_sv_v2_grace_carries_you
set -euo pipefail
cd "$(dirname "$0")"

CATEGORY="${1:-}"
if [ -z "$CATEGORY" ]; then
  echo "用法: $0 <album_category>"
  echo ""
  echo "v2 专辑 (15 × 20 = 300):"
  python3 - <<'PY'
import json
from pathlib import Path
cat = json.loads(Path("stateverge_vocal_albums_v2.json").read_text(encoding="utf-8"))
for e in cat:
    print(f"  {e['category']}")
PY
  exit 1
fi

ROOT="/Volumes/SV_BACKUP/suno/stateverge_vocal_v2"
OUT="${ROOT}/${CATEGORY}"
mkdir -p "$OUT"

python3 build_stateverge_v2_batch.py >/dev/null

EXISTING=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
echo "专辑: $CATEGORY (v2)"
echo "目录: $OUT"
echo "已有: ${EXISTING} 首  目标: 20 首"
echo ""

python3 suno_batch_auto.py \
  --prompts-file stateverge_vocal_albums_v2.json \
  --only-category "$CATEGORY" \
  --library-root "$OUT" \
  --no-wait-enter
