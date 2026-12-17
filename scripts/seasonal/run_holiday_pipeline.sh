#!/usr/bin/env bash
# Holiday project: force daemon + MV watcher (no PiAPI).
#
# First time or after upgrade:
#   scripts/seasonal/install_holiday_suno_ui.sh
# Re-login if session expired:
#   .venv_suno/bin/python3 scripts/suno/suno_reauth.py
#
#   scripts/seasonal/run_holiday_pipeline.sh
#
# The force daemon checks every 3 min and restarts supervisor/batch if dead or stale.
set -uo pipefail

REPO="/Users/ziweizhang/StateVerge"
LOG_DIR="$REPO/data/holiday_albums"
VENV="$REPO/.venv_suno"
mkdir -p "$LOG_DIR"

export SUNO_HEADLESS=0
export SUNO_UI_ONLY=1
export SUNO_CHANNEL="${SUNO_CHANNEL:-chrome}"
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"
export PYTHONUNBUFFERED=1
export HOLIDAY_DAEMON_CHECK_SEC="${HOLIDAY_DAEMON_CHECK_SEC:-180}"
export HOLIDAY_STALE_SEC="${HOLIDAY_STALE_SEC:-1200}"

if [[ ! -x "$VENV/bin/python3" ]]; then
  echo "Missing $VENV — run: scripts/seasonal/install_holiday_suno_ui.sh"
  exit 1
fi

pkill -f "supervise_holiday_suno_piapi" 2>/dev/null || true
pkill -f "supervise_holiday_suno_api" 2>/dev/null || true
pkill -f "suno_pipeline/generate.py" 2>/dev/null || true

if ! pgrep -f "holiday_force_daemon.sh" >/dev/null 2>&1; then
  nohup "$REPO/scripts/seasonal/holiday_force_daemon.sh" >>"$LOG_DIR/_force_daemon.log" 2>&1 &
  echo "force-daemon pid=$!"
else
  echo "force-daemon already running"
fi

echo "Logs:"
echo "  tail -f $LOG_DIR/_force_daemon.log"
echo "  tail -f $LOG_DIR/_suno_master.log"
echo "  tail -f $LOG_DIR/_suno_supervisor.log"
echo "  tail -f $LOG_DIR/_watch.log"
