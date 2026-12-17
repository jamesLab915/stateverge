#!/bin/bash
# StateVerge Music 国语 v3 — generate all albums below 20 songs.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"
# shellcheck source=resolve_zh_audio_root.sh
source "$SCRIPT_DIR/resolve_zh_audio_root.sh"

ROOT="$(resolve_zh_audio_root)" || exit 1
CATALOG="stateverge_music_v3_zh_catalog.json"
TARGET_PER_ALBUM=20
LOG_DIR="${STATEVERGE_LOG_DIR:-/Users/ziweizhang/StateVerge_Control_Center/logs/music_mv}"
mkdir -p "$LOG_DIR" "$ROOT"
STAMP="$(date +%Y%m%d_%H%M%S)"
LOG="$LOG_DIR/v3_zh_expand_to_300_${STAMP}.log"

export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"

echo "=== v3_zh expand to 300 start $(date -Iseconds) ===" | tee -a "$LOG"

PENDING=()
TOTAL_NOW=0
CATEGORIES=$(python3 - <<PY
import json
from pathlib import Path
cat = json.loads(Path("$CATALOG").read_text(encoding="utf-8"))
for e in cat:
    print(e["category"])
PY
)

while IFS= read -r cat; do
  [ -n "$cat" ] || continue
  d="$ROOT/$cat"
  mkdir -p "$d"
  n=$(find "$d" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' -o -iname '*.m4a' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
  TOTAL_NOW=$((TOTAL_NOW + n))
  if [ "$n" -lt "$TARGET_PER_ALBUM" ]; then
    PENDING+=("$cat")
    echo "pending $cat: ${n}/${TARGET_PER_ALBUM}" | tee -a "$LOG"
  fi
done <<< "$CATEGORIES"

echo "current_total=$TOTAL_NOW target=300 pending_albums=${#PENDING[@]}" | tee -a "$LOG"

if [ "${#PENDING[@]}" -eq 0 ]; then
  echo "=== all zh albums full; total=$TOTAL_NOW ===" | tee -a "$LOG"
  exit 0
fi

for cat in "${PENDING[@]}"; do
  echo "=== START $cat $(date -Iseconds) ===" | tee -a "$LOG"
  if ./generate_stateverge_v3_zh_album.sh "$cat" >>"$LOG" 2>&1; then
    echo "=== OK $cat ===" | tee -a "$LOG"
  else
    echo "=== FAILED $cat ===" | tee -a "$LOG"
  fi
done

TOTAL_AFTER=0
while IFS= read -r cat; do
  [ -n "$cat" ] || continue
  d="$ROOT/$cat"
  n=$(find "$d" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' -o -iname '*.m4a' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
  TOTAL_AFTER=$((TOTAL_AFTER + n))
done <<< "$CATEGORIES"
echo "=== zh done total=$TOTAL_AFTER / 300 ===" | tee -a "$LOG"
