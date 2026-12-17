#!/bin/bash
# EN (stateverge_vocal_v2) then ZH (stateverge_music_v3_zh) — sequential Suno batch.
# Same browser profile; do not run two expand scripts in parallel.
set -euo pipefail
cd "$(dirname "$0")"

LOG_DIR="${STATEVERGE_LOG_DIR:-/Users/ziweizhang/StateVerge_Control_Center/logs/music_mv}"
mkdir -p "$LOG_DIR"
STAMP="$(date +%Y%m%d_%H%M%S)"
LOG="$LOG_DIR/both_music_expand_${STAMP}.log"

export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"

FAILED=0

echo "=== both music expand start $(date -Iseconds) ===" | tee -a "$LOG"
echo "Phase 1: English StateVerge Music (v2)" | tee -a "$LOG"
if ! ./expand_stateverge_v2_to_300.sh >>"$LOG" 2>&1; then
  echo "WARN: EN expand exited non-zero" | tee -a "$LOG"
  FAILED=1
fi

echo "Phase 2: 国语 StateVerge Music (v3_zh)" | tee -a "$LOG"
if ! ./expand_stateverge_v3_zh_to_300.sh >>"$LOG" 2>&1; then
  echo "WARN: ZH expand exited non-zero" | tee -a "$LOG"
  FAILED=1
fi

echo "=== both music expand done $(date -Iseconds) failed=$FAILED ===" | tee -a "$LOG"
exit "$FAILED"
