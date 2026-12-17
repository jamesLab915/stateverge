#!/usr/bin/env bash
# Loop holiday Suno API batch until queue complete; register catalog + assemble MVs.
set -uo pipefail

REPO="/Users/ziweizhang/StateVerge"
LOG="$REPO/data/holiday_albums/_suno_api_supervisor.log"
LOCK="$REPO/data/holiday_albums/_suno_api_supervisor.pid"
PY="$REPO/.venv_audio/bin/python3"
SLEEP="${SUNO_API_RETRY_SEC:-60}"

export SUNO_HEADLESS=1
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"

if [[ -f "$LOCK" ]]; then
  old=$(cat "$LOCK" 2>/dev/null || true)
  if [[ -n "$old" ]] && kill -0 "$old" 2>/dev/null; then
    echo "[supervisor] already running pid=$old"
    exit 0
  fi
fi
echo $$ >"$LOCK"
trap 'rm -f "$LOCK"' EXIT

echo "[supervisor] $(date '+%Y-%m-%d %H:%M:%S') start" | tee "$LOG"

while true; do
  pending=$("$PY" "$REPO/scripts/seasonal/holiday_pending_count.py" 2>/dev/null | sed -n 's/^pending_variants=//p')
  pending="${pending:-33}"
  if [[ "$pending" -eq 0 ]]; then
    echo "[supervisor] all variants 24/24" | tee -a "$LOG"
    exit 0
  fi
  echo "[supervisor] pending_variants=$pending" | tee -a "$LOG"
  if ! SUNO_BATCH_LIMIT="${SUNO_BATCH_LIMIT:-3}" "$REPO/scripts/seasonal/run_holiday_suno_api.sh" >>"$LOG" 2>&1; then
    echo "[supervisor] batch error — sleep ${SLEEP}s" | tee -a "$LOG"
  fi
  "$PY" "$REPO/scripts/seasonal/dedup_holiday_inbox.py" >>"$LOG" 2>&1 || true
  "$PY" "$REPO/scripts/music_library/register_holiday_albums.py" >>"$LOG" 2>&1 || true
  if [[ "${HOLIDAY_SONGS_ONLY:-1}" != "1" ]]; then
    "$REPO/scripts/seasonal/assemble_ready_holidays.sh" >>"$LOG" 2>&1 || true
  fi
  sleep "$SLEEP"
done
