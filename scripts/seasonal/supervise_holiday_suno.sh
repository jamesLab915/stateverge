#!/usr/bin/env bash
# Supervise holiday Suno master queue until all 33 variants have 24 mp3 each.
set -uo pipefail

REPO="/Users/ziweizhang/StateVerge"
PROFILE="$REPO/data/suno_browser_profile"
LOG="$REPO/data/holiday_albums/_suno_supervisor.log"
MASTER="$REPO/scripts/seasonal/run_all_holiday_suno.sh"
PENDING_PY="$REPO/scripts/seasonal/holiday_pending_count.py"
RETRY_SEC="${SUNO_SUPERVISOR_RETRY_SEC:-90}"

export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"
export SUNO_HEADLESS=0
export SUNO_UI_ONLY=1
export SUNO_CHANNEL="${SUNO_CHANNEL:-chrome}"
export PYTHONUNBUFFERED=1

mkdir -p "$(dirname "$LOG")"

log() {
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG"
}

unlock_profile() {
  SUNO_LOCKS_ONLY=1 bash "$REPO/scripts/seasonal/kill_suno_stale.sh" >>"$LOG" 2>&1 || true
}

wait_idle() {
  while pgrep -f "suno_batch_auto.py" >/dev/null 2>&1; do
    log "waiting for existing suno_batch_auto …"
    sleep 20
  done
}

pending_count() {
  "$REPO/.venv_audio/bin/python3" "$PENDING_PY" 2>/dev/null | sed -n 's/^pending_variants=//p'
}

log "supervisor start pid=$$ args=${*:-all holidays}"

LOCK="$REPO/data/holiday_albums/.suno_supervisor.pid"
if [[ -f "$LOCK" ]]; then
  old=$(cat "$LOCK" 2>/dev/null || true)
  if [[ -n "$old" ]] && kill -0 "$old" 2>/dev/null; then
    log "supervisor already running (pid $old) — exit"
    exit 0
  fi
fi
echo $$ >"$LOCK"
trap 'rm -f "$LOCK"' EXIT

while true; do
  n=$(pending_count)
  n="${n:-33}"
  if [[ "$n" -eq 0 ]]; then
    log "all holiday variants at 24/24 — supervisor done"
    exit 0
  fi
  log "pending variants: $n"

  wait_idle
  unlock_profile
  log "launch run_all_holiday_suno.sh ${*:-}"
  if "$MASTER" "$@"; then
    n=$(pending_count)
    n="${n:-0}"
    if [[ "$n" -eq 0 ]]; then
      log "master finished and all variants complete"
      exit 0
    fi
    log "master finished but $n variants still pending — retry in ${RETRY_SEC}s"
  else
    code=$?
    log "master exited code=$code — kill stale batch/browser, retry in ${RETRY_SEC}s"
    SUNO_KILL_BATCH=1 bash "$REPO/scripts/seasonal/kill_suno_stale.sh" >>"$LOG" 2>&1 || true
    sleep 3
    unlock_profile
  fi
  sleep "$RETRY_SEC"
done
