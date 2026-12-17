#!/bin/bash
# StateVerge Music · Overnight Ambient — generate + download one volume via Suno
# Usage: ./generate_overnight_ambient_album.sh sv_overnight_ambient_vol01
set -euo pipefail
cd "$(dirname "$0")"

CATEGORY="${1:-sv_overnight_ambient_vol01}"
ROOT="/Volumes/SV_BACKUP/suno/stateverge_overnight_ambient"
FALLBACK="/Volumes/SV_CACHE/suno/stateverge_overnight_ambient"

export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"

python3 build_overnight_ambient_catalog.py >/dev/null

if [ -d "$ROOT" ]; then
  OUT="${ROOT}/${CATEGORY}"
else
  OUT="${FALLBACK}/${CATEGORY}"
fi
mkdir -p "$OUT"

EXISTING=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
TARGET=$(python3 -c "
import json
from pathlib import Path
cat=json.loads(Path('stateverge_overnight_ambient_catalog.json').read_text())
for a in cat:
    if a['category']=='$CATEGORY':
        print(a.get('target',10)); break
else:
    print(10)
")

echo "Series: StateVerge Music · Overnight Ambient"
echo "Album:  $CATEGORY"
echo "Dir:    $OUT"
echo "已有:   ${EXISTING} 首  目标: ${TARGET} 首"
echo ""

python3 suno_batch_auto.py \
  --prompts-file stateverge_overnight_ambient_catalog.json \
  --only-category "$CATEGORY" \
  --library-root "$OUT" \
  --no-wait-enter
