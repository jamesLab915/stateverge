#!/bin/bash
# StateVerge Music · Overnight Ambient — generate all 10 volumes (100 songs)
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

ROOT="/Volumes/SV_BACKUP/suno/stateverge_overnight_ambient"
FALLBACK="/Volumes/SV_CACHE/suno/stateverge_overnight_ambient"
CATALOG="stateverge_overnight_ambient_catalog.json"
TARGET_PER_VOL=10
LOG_DIR="${STATEVERGE_LOG_DIR:-/Users/ziweizhang/StateVerge_Control_Center/logs/music_overnight_ambient}"
mkdir -p "$LOG_DIR"
STAMP="$(date +%Y%m%d_%H%M%S)"
LOG="$LOG_DIR/overnight_ambient_expand_100_${STAMP}.log"

export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"

if [ -d "$ROOT" ]; then
  AUDIO_ROOT="$ROOT"
else
  AUDIO_ROOT="$FALLBACK"
fi
mkdir -p "$AUDIO_ROOT"

python3 build_overnight_ambient_catalog.py >>"$LOG" 2>&1

echo "=== overnight_ambient expand to 100 start $(date -Iseconds) ===" | tee -a "$LOG"
echo "audio_root=$AUDIO_ROOT" | tee -a "$LOG"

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
  d="$AUDIO_ROOT/$cat"
  mkdir -p "$d"
  n=$(find "$d" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' -o -iname '*.m4a' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
  TOTAL_NOW=$((TOTAL_NOW + n))
  if [ "$n" -lt "$TARGET_PER_VOL" ]; then
    PENDING+=("$cat")
    echo "pending $cat: ${n}/${TARGET_PER_VOL}" | tee -a "$LOG"
  fi
done <<< "$CATEGORIES"

echo "current_total=$TOTAL_NOW target=100 pending_volumes=${#PENDING[@]}" | tee -a "$LOG"

if [ "${#PENDING[@]}" -eq 0 ]; then
  echo "=== all overnight ambient volumes full; total=$TOTAL_NOW ===" | tee -a "$LOG"
  exit 0
fi

for cat in "${PENDING[@]}"; do
  echo "=== START $cat $(date -Iseconds) ===" | tee -a "$LOG"
  if ./generate_overnight_ambient_album.sh "$cat" >>"$LOG" 2>&1; then
    echo "=== OK $cat ===" | tee -a "$LOG"
  else
    echo "=== FAILED $cat (continuing) ===" | tee -a "$LOG"
  fi
done

TOTAL_AFTER=0
while IFS= read -r cat; do
  [ -n "$cat" ] || continue
  d="$AUDIO_ROOT/$cat"
  n=$(find "$d" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' -o -iname '*.m4a' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
  TOTAL_AFTER=$((TOTAL_AFTER + n))
done <<< "$CATEGORIES"
echo "=== overnight_ambient done total=$TOTAL_AFTER / 100 ===" | tee -a "$LOG"
