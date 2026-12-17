#!/bin/bash
# Keep EN→ZH Suno expansion running; restart after failures or stalls.
# One suno_batch at a time (shared browser profile).
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_DIR="${STATEVERGE_LOG_DIR:-/Users/ziweizhang/StateVerge_Control_Center/logs/music_mv}"
mkdir -p "$LOG_DIR"
SUP_LOG="$LOG_DIR/both_expand_supervisor.log"

export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"
export PYTHONUNBUFFERED=1

log() {
  echo "[$(date -Iseconds)] $*" | tee -a "$SUP_LOG"
}

wait_for_suno_idle() {
  local tries=0
  while pgrep -f "suno_batch_auto.py" >/dev/null 2>&1; do
    tries=$((tries + 1))
    if [ "$tries" -eq 1 ]; then
      log "waiting for existing suno_batch_auto to finish …"
    fi
    sleep 30
  done
}

clear_profile_locks() {
  local profile="$HOME/StateVerge/data/suno_browser_profile"
  for f in SingletonLock SingletonCookie SingletonSocket; do
    rm -f "$profile/$f" 2>/dev/null || true
  done
}

log "supervisor start pid=$$"

while true; do
  wait_for_suno_idle
  clear_profile_locks

  log "launching expand_both_music_to_300.sh"
  if "$SCRIPT_DIR/expand_both_music_to_300.sh"; then
    log "expand finished successfully — supervisor exit"
    exit 0
  fi

  code=$?
  log "expand exited code=$code — retry in 180s (do not close Chromium if visible)"
  sleep 180
done
