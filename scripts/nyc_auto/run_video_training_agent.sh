#!/bin/zsh
# Video Training Agent — daily hands-off train (no YouTube upload/publish).
set -u

REPO="/Users/ziweizhang/StateVerge"
LOGDIR="/Users/ziweizhang/StateVerge_Control_Center/logs"
mkdir -p "$LOGDIR" \
  "$REPO/data/video_training/models/backups" \
  "$REPO/data/video_training/datasets" \
  "$REPO/data/video_training/reports" \
  "$REPO/data/edit_agent/inbox"

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export LANG="en_US.UTF-8"
export LC_ALL="en_US.UTF-8"
export PYTHONPATH="$REPO/src:$REPO/scripts:$REPO/scripts/nyc_auto${PYTHONPATH:+:$PYTHONPATH}"

cd "$REPO" || exit 1

echo "==== $(date '+%Y-%m-%d %H:%M:%S %Z') video_training_agent start ===="

/usr/bin/caffeinate -is "$REPO/.venv/bin/python3" \
  "$REPO/scripts/nyc_auto/video_training_agent_v1.py" \
  run
rc=$?

echo "==== $(date '+%Y-%m-%d %H:%M:%S %Z') video_training_agent done rc=$rc ===="
exit $rc
