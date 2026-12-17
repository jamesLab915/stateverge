#!/usr/bin/env bash
# Wait for a running process (PID) to finish, then kick off a holiday Suno run.
# Used to queue a second batch behind an in-flight one so they never share the
# logged-in browser profile at the same time.
#
# Usage: run_after_pid.sh <pid> <holiday> [extra args for run_holiday_suno.sh]
set -uo pipefail

PID="${1:?usage: run_after_pid.sh <pid> <holiday> [extra args]}"
shift
HOLIDAY="${1:?usage: run_after_pid.sh <pid> <holiday> [extra args]}"
shift || true

REPO="/Users/ziweizhang/StateVerge"
LOG="$REPO/data/holiday_albums/$HOLIDAY/_suno_run.log"
mkdir -p "$(dirname "$LOG")"

echo "[queue] $(date '+%H:%M:%S') waiting for pid $PID before running $HOLIDAY" | tee -a "$LOG"
# Use ps (read-only) rather than `kill -0`: the latter is blocked by the sandbox
# for processes in another session and would exit the wait loop immediately.
while ps -p "$PID" >/dev/null 2>&1; do sleep 30; done
echo "[queue] $(date '+%H:%M:%S') pid $PID ended — starting $HOLIDAY" | tee -a "$LOG"

export SUNO_HEADLESS=1
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"

"$REPO/scripts/suno/run_holiday_suno.sh" "$HOLIDAY" --no-wait-enter "$@" >>"$LOG" 2>&1
rc=$?
echo "[queue] $(date '+%H:%M:%S') $HOLIDAY run exited rc=$rc" | tee -a "$LOG"
exit $rc
