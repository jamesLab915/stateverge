#!/bin/bash
# StateVerge v2 — generate all albums that are below target (20 songs each).
# Target library size: 300 songs (15 albums × 20).
set -euo pipefail
cd "$(dirname "$0")"

ROOT="/Volumes/SV_BACKUP/suno/stateverge_vocal_v2"
TARGET_PER_ALBUM=20
LOG_DIR="${STATEVERGE_LOG_DIR:-/Users/ziweizhang/StateVerge_Control_Center/logs/music_mv}"
mkdir -p "$LOG_DIR"
STAMP="$(date +%Y%m%d_%H%M%S)"
LOG="$LOG_DIR/v2_expand_to_300_${STAMP}.log"

export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"

python3 build_stateverge_v2_batch.py >>"$LOG" 2>&1

echo "=== v2 expand to 300 start $(date -Iseconds) ===" | tee -a "$LOG"

PENDING=()
TOTAL_NOW=0
CATEGORIES=$(python3 - <<'PY'
import json
from pathlib import Path
cat = json.loads(Path("stateverge_vocal_albums_v2.json").read_text(encoding="utf-8"))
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

# Also queue brand-new album dirs from catalog (0 files)
python3 - <<'PY' >>"$LOG" 2>&1
import json
from pathlib import Path
root = Path("/Volumes/SV_BACKUP/suno/stateverge_vocal_v2")
cat = json.loads(Path("stateverge_vocal_albums_v2.json").read_text(encoding="utf-8"))
for entry in cat:
    name = entry["category"]
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    n = len([p for p in d.iterdir() if p.is_file() and p.suffix.lower() in {".mp3", ".wav", ".m4a"} and not p.name.startswith("._")])
    print(f"catalog {name}: {n}/20")
PY

echo "current_total=$TOTAL_NOW target=300 pending_albums=${#PENDING[@]}" | tee -a "$LOG"

if [ "${#PENDING[@]}" -eq 0 ]; then
  echo "=== all albums full; total=$TOTAL_NOW ===" | tee -a "$LOG"
  exit 0
fi

for cat in "${PENDING[@]}"; do
  echo "=== START $cat $(date -Iseconds) ===" | tee -a "$LOG"
  if ./generate_stateverge_v2_album.sh "$cat" >>"$LOG" 2>&1; then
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
echo "=== done total=$TOTAL_AFTER / 300 ===" | tee -a "$LOG"
