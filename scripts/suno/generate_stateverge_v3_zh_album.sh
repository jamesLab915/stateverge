#!/bin/bash
# StateVerge Music 国语 v3 — single album generate + download (target 20).
# Usage: ./generate_stateverge_v3_zh_album.sh sv_v3_zh_healing_00
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

CATEGORY="${1:-}"
CATALOG="stateverge_music_v3_zh_catalog.json"
if [ -z "$CATEGORY" ]; then
  echo "用法: $0 <album_category>"
  echo ""
  echo "国语 v3 专辑 (15 × 20 = 300):"
  python3 - <<PY
import json
from pathlib import Path
cat = json.loads(Path("$CATALOG").read_text(encoding="utf-8"))
for e in cat:
    print(f"  {e['category']}")
PY
  exit 1
fi

# shellcheck source=resolve_zh_audio_root.sh
source "$SCRIPT_DIR/resolve_zh_audio_root.sh"
ROOT="$(resolve_zh_audio_root)" || exit 1
OUT="${ROOT}/${CATEGORY}"
mkdir -p "$OUT"

EXISTING=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' -o -iname '*.m4a' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
echo "专辑: $CATEGORY (v3_zh)"
echo "目录: $OUT"
echo "已有: ${EXISTING} 首  目标: 20 首"
echo ""

python3 suno_batch_auto.py \
  --prompts-file "$CATALOG" \
  --only-category "$CATEGORY" \
  --library-root "$OUT" \
  --no-wait-enter
