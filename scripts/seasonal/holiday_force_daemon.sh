#!/usr/bin/env bash
# Force-complete daemon for the holiday Suno pipeline (792 songs).
#
# Runs until pending_variants=0. Every CHECK_SEC:
#   - ensures watcher + supervisor are alive
#   - detects stale suno_batch (no master log progress) and kills + restarts
#   - restarts everything if both supervisor and batch are down
#
# Usage:
#   scripts/seasonal/holiday_force_daemon.sh          # foreground
#   nohup scripts/seasonal/holiday_force_daemon.sh >> data/holiday_albums/_force_daemon.log 2>&1 &
#
# Env:
#   HOLIDAY_DAEMON_CHECK_SEC=180    check interval (default 3 min)
#   HOLIDAY_STALE_SEC=900             kill batch if master log idle this long (15 min default; pipeline uses 1200=20 min)
#   SUNO_HEADLESS=0                   headful Chrome by default
set -uo pipefail

REPO="/Users/ziweizhang/StateVerge"
LOG="$REPO/data/holiday_albums/_force_daemon.log"
MASTER_LOG="$REPO/data/holiday_albums/_suno_master.log"
LOCK="$REPO/data/holiday_albums/.holiday_force_daemon.pid"
CHECK_SEC="${HOLIDAY_DAEMON_CHECK_SEC:-180}"
STALE_SEC="${HOLIDAY_STALE_SEC:-900}"

export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"
export SUNO_HEADLESS=0
export SUNO_UI_ONLY=1
export SUNO_CHANNEL="${SUNO_CHANNEL:-chrome}"
export PYTHONUNBUFFERED=1

mkdir -p "$(dirname "$LOG")"

log() {
  echo "[force $(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG"
}

pending_count() {
  "$REPO/.venv_audio/bin/python3" "$REPO/scripts/seasonal/holiday_pending_count.py" 2>/dev/null \
    | sed -n 's/^pending_variants=//p'
}

master_log_idle_sec() {
  if [[ ! -f "$MASTER_LOG" ]]; then
    echo 999999
    return
  fi
  local now mtime
  now=$(date +%s)
  mtime=$(stat -f %m "$MASTER_LOG" 2>/dev/null || stat -c %Y "$MASTER_LOG" 2>/dev/null || echo "$now")
  echo $((now - mtime))
}

supervisor_running() {
  pgrep -f "supervise_holiday_suno.sh" >/dev/null 2>&1
}

batch_running() {
  pgrep -f "suno_batch_auto.py" >/dev/null 2>&1
}

watcher_running() {
  pgrep -f "watch_holiday_progress.sh" >/dev/null 2>&1
}

kill_batch_and_browser() {
  log "kill stale batch + browser"
  SUNO_KILL_BATCH=1 bash "$REPO/scripts/seasonal/kill_suno_stale.sh" >>"$LOG" 2>&1 || true
  sleep 3
}

ensure_watcher() {
  if watcher_running; then
    return
  fi
  log "start watch_holiday_progress.sh"
  nohup "$REPO/scripts/seasonal/watch_holiday_progress.sh" >>"$REPO/data/holiday_albums/_watch.log" 2>&1 &
}

ensure_supervisor() {
  if supervisor_running; then
    return
  fi
  log "start supervise_holiday_suno.sh"
  nohup "$REPO/scripts/seasonal/supervise_holiday_suno.sh" \
    >>"$REPO/data/holiday_albums/_suno_supervisor.log" 2>&1 &
  sleep 2
}

restart_pipeline() {
  log "full pipeline restart"
  kill_batch_and_browser
  pkill -f "supervise_holiday_suno.sh" 2>/dev/null || true
  sleep 2
  rm -f "$REPO/data/holiday_albums/.suno_supervisor.pid"
  ensure_watcher
  ensure_supervisor
}

# ── single instance ──────────────────────────────────────────────────────────
if [[ -f "$LOCK" ]]; then
  old=$(cat "$LOCK" 2>/dev/null || true)
  if [[ -n "$old" ]] && kill -0 "$old" 2>/dev/null; then
    log "daemon already running (pid $old) — exit"
    exit 0
  fi
fi
echo $$ >"$LOCK"
trap 'rm -f "$LOCK"' EXIT

log "daemon start pid=$$ check=${CHECK_SEC}s stale=${STALE_SEC}s headless=${SUNO_HEADLESS}"

# bootstrap
ensure_watcher
ensure_supervisor

while true; do
  n=$(pending_count)
  n="${n:-33}"

  if [[ "$n" -eq 0 ]]; then
    log "all variants 24/24 — daemon done"
    exit 0
  fi

  idle=$(master_log_idle_sec)
  sup=0; bat=0; wat=0
  supervisor_running && sup=1
  batch_running && bat=1
  watcher_running && wat=1

  log "tick pending=$n sup=$sup bat=$bat watch=$wat master_idle=${idle}s"

  if [[ "$bat" -eq 1 && "$idle" -ge "$STALE_SEC" ]]; then
    log "stale batch (no master log for ${idle}s) — recycle"
    kill_batch_and_browser
    ensure_watcher
    ensure_supervisor
  elif [[ "$sup" -eq 0 && "$bat" -eq 0 ]]; then
    log "supervisor+batch both down — restart"
    restart_pipeline
  elif [[ "$sup" -eq 0 ]]; then
    log "supervisor down (batch=$bat) — start supervisor"
    ensure_supervisor
  elif [[ "$wat" -eq 0 ]]; then
    ensure_watcher
  fi

  sleep "$CHECK_SEC"
done
