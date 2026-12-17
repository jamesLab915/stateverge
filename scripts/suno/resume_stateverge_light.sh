#!/bin/bash
# Resume incomplete StateVerge Light albums after interrupted batch.
set -euo pipefail
cd "$(dirname "$0")"

ROOT="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums/stateverge_light"
LOG="${ROOT}/generation_resume.log"

log() { echo "[$(date '+%H:%M:%S')] $*" | tee -a "$LOG"; }

python3 build_stateverge_light_batch.py >>"$LOG" 2>&1

count_canonical() {
  local cat="$1"
  find "${ROOT}/${cat}" -maxdepth 1 -name "${cat}_*.mp3" 2>/dev/null | wc -l | tr -d ' '
}

log "=== Resume StateVerge Light ==="

PIANO=$(count_canonical sv_light_piano_instrumental)
FAITH=$(count_canonical sv_light_faith_inspired)
log "Before: piano_instrumental=${PIANO}/20 faith_inspired=${FAITH}/20"

if [ "$PIANO" -lt 20 ]; then
  log "Step 1: download-only piano_instrumental (workspace may already have clips)"
  python3 suno_batch_auto.py \
    --prompts-file stateverge_light_albums.json \
    --only-category sv_light_piano_instrumental \
    --library-root "${ROOT}/sv_light_piano_instrumental" \
    --download-only \
    --no-wait-enter 2>&1 | tee -a "$LOG" || true
  PIANO=$(count_canonical sv_light_piano_instrumental)
  log "After download-only: piano_instrumental=${PIANO}/20"
fi

if [ "$PIANO" -lt 20 ]; then
  log "Step 2: full generate piano_instrumental (need $((20 - PIANO)) more)"
  ./generate_stateverge_light.sh sv_light_piano_instrumental 2>&1 | tee -a "$LOG"
  PIANO=$(count_canonical sv_light_piano_instrumental)
  log "After full generate: piano_instrumental=${PIANO}/20"
fi

FAITH=$(count_canonical sv_light_faith_inspired)
if [ "$FAITH" -lt 20 ]; then
  log "Step 3: resume faith_inspired (need $((20 - FAITH)) more)"
  ./generate_stateverge_light.sh sv_light_faith_inspired 2>&1 | tee -a "$LOG"
  FAITH=$(count_canonical sv_light_faith_inspired)
  log "After resume: faith_inspired=${FAITH}/20"
fi

TOTAL=0
for d in "${ROOT}"/sv_light_*; do
  c=$(find "$d" -maxdepth 1 -name 'sv_light_*_*.mp3' 2>/dev/null | wc -l | tr -d ' ')
  log "  $(basename "$d"): ${c}/20"
  TOTAL=$((TOTAL + c))
done
log "=== Done: TOTAL ${TOTAL}/200 ==="
