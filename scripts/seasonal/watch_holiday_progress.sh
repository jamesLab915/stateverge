#!/usr/bin/env bash
# Poll holiday inbox; register catalog when variants reach 24/24.
# MV assembly is off by default (HOLIDAY_SONGS_ONLY=1). Set HOLIDAY_SONGS_ONLY=0 to enable.
#
# Usage:
#   scripts/seasonal/watch_holiday_progress.sh          # default 15 min interval
#   HOLIDAY_WATCH_SEC=600 scripts/seasonal/watch_holiday_progress.sh
set -uo pipefail

REPO="/Users/ziweizhang/StateVerge"
LOG="$REPO/data/holiday_albums/_watch.log"
INTERVAL="${HOLIDAY_WATCH_SEC:-900}"
PY="$REPO/.venv_audio/bin/python3"

batch_running() {
  pgrep -f "suno_batch_auto.py" >/dev/null 2>&1
}

mkdir -p "$(dirname "$LOG")"
echo "[watch] $(date '+%Y-%m-%d %H:%M:%S') started (interval ${INTERVAL}s)" | tee -a "$LOG"

while true; do
  echo "[watch] $(date '+%Y-%m-%d %H:%M:%S') tick" | tee -a "$LOG"

  if [[ -x "$REPO/.venv_suno/bin/python3" ]]; then
    "$REPO/.venv_suno/bin/python3" "$REPO/scripts/seasonal/align_holiday_inbox_manifest.py" \
      --all-complete --local-only --skip-register >>"$LOG" 2>&1 || true
  fi

  if batch_running; then
    echo "[watch] suno_batch active — skip playlist sync (uses browser profile)" | tee -a "$LOG"
  else
    "$REPO/scripts/seasonal/build_holiday_suno_playlists.sh" >>"$LOG" 2>&1 || true
  fi

  "$PY" "$REPO/scripts/music_library/register_holiday_albums.py" >>"$LOG" 2>&1 || true
  "$PY" "$REPO/scripts/music_en/build_en_title_manifest.py" >>"$LOG" 2>&1 || true
  "$PY" "$REPO/scripts/seasonal/dedup_holiday_inbox.py" >>"$LOG" 2>&1 || true
  if [[ "${HOLIDAY_SONGS_ONLY:-1}" != "1" ]]; then
    "$REPO/scripts/seasonal/assemble_ready_holidays.sh" >>"$LOG" 2>&1 || true
  fi
  "$PY" "$REPO/scripts/seasonal/holiday_project_status.py" >>"$LOG" 2>&1 || true
  sleep "$INTERVAL"
done
