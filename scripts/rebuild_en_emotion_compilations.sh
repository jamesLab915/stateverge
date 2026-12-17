#!/bin/bash
# Rebuild ALL 7 EN emotion compilations with the now-fuller library (60 min each).
# Sequential renders (each is a 60-min 1080p encode). Writes *_upload_meta.json +
# chapters + thumbnail per bucket. Upload is a SEPARATE step after this finishes.
set -uo pipefail
cd "$(dirname "$0")/.."

PY="$PWD/.venv-youtube/bin/python"
LOG_DIR="$HOME/StateVerge/data/suno_supplement"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/en_compilations.log"

say() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG"; }

BUCKETS=(anxiety sleep loneliness strength hope healing morning_prayer)

say "##### EN EMOTION COMPILATION REBUILD START (${#BUCKETS[@]} buckets) #####"
for b in "${BUCKETS[@]}"; do
  say "═══ render: en/$b (60m) ═══"
  "$PY" scripts/build_emotion_compilation.py --channel en --emotion "$b" --minutes 60 >>"$LOG" 2>&1
  say "── done: en/$b (exit $?) ──"
done
say "##### EN COMPILATION REBUILD COMPLETE — upload next #####"
