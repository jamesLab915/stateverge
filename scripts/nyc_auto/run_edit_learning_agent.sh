#!/bin/zsh
# Daily FULL-autonomy edit learning + publish cycle.
set -u

REPO="/Users/ziweizhang/StateVerge"
LOGDIR="/Users/ziweizhang/StateVerge_Control_Center/logs"
mkdir -p "$LOGDIR" "$REPO/data/edit_agent/models/backups" "$REPO/data/edit_agent/inbox"

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export LANG="en_US.UTF-8"
export LC_ALL="en_US.UTF-8"

cd "$REPO" || exit 1

echo "==== $(date '+%Y-%m-%d %H:%M:%S %Z') edit_learning_agent AUTONOMOUS start ===="

/usr/bin/caffeinate -is "$REPO/.venv/bin/python3" \
  "$REPO/scripts/nyc_auto/edit_learning_agent_v1.py" \
  autonomous-cycle
rc=$?

echo "==== $(date '+%Y-%m-%d %H:%M:%S %Z') edit_learning_agent AUTONOMOUS done rc=$rc ===="
exit $rc
