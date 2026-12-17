#!/bin/zsh
# Daily training entrypoint — delegates to Video Training Agent (no upload).
# Kept as thin wrapper so existing LaunchAgent com.stateverge.driving_value_train
# still works without double-training logic divergence.
set -u

REPO="/Users/ziweizhang/StateVerge"
LOGDIR="/Users/ziweizhang/StateVerge_Control_Center/logs"
mkdir -p "$LOGDIR"

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export LANG="en_US.UTF-8"
export LC_ALL="en_US.UTF-8"
export PYTHONPATH="$REPO/src:$REPO/scripts:$REPO/scripts/nyc_auto${PYTHONPATH:+:$PYTHONPATH}"

cd "$REPO" || exit 1

echo "==== $(date '+%Y-%m-%d %H:%M:%S %Z') driving_value_train → video_training_agent ===="

# If the dedicated 06:30 agent already succeeded today, skip.
if "$REPO/.venv/bin/python3" -c "
from video_training_agent_v1 import training_ran_today
import sys
sys.exit(0 if training_ran_today() else 1)
"; then
  echo "skip: video_training_agent already succeeded today"
  echo "==== $(date '+%Y-%m-%d %H:%M:%S %Z') driving_value_train done rc=0 (skipped) ===="
  exit 0
fi

/usr/bin/caffeinate -is "$REPO/.venv/bin/python3" \
  "$REPO/scripts/nyc_auto/video_training_agent_v1.py" \
  run
rc=$?

echo "==== $(date '+%Y-%m-%d %H:%M:%S %Z') driving_value_train done rc=$rc ===="
exit $rc
