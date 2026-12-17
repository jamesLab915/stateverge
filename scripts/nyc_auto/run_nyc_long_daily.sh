#!/bin/zsh
# Daily NYC long-form build + upload (DJI source).
# Default audio: cleaned ambience (Demucs remove vocals + music).
set -u

REPO="/Users/ziweizhang/StateVerge"
LOGDIR="/Users/ziweizhang/StateVerge_Control_Center/logs"
mkdir -p "$LOGDIR"

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export LANG="en_US.UTF-8"
export LC_ALL="en_US.UTF-8"

cd "$REPO" || exit 1

echo "==== $(date '+%Y-%m-%d %H:%M:%S %Z') run_nyc_long_daily start ===="

# Privacy defaults to config value ("scheduled" -> publishes at publish_hour_local).
# Pass STATEVERGE_NYC_LONG_PRIVACY to override (e.g. public|unlisted).
PRIVACY_ARG=()
if [ -n "${STATEVERGE_NYC_LONG_PRIVACY:-}" ]; then
  PRIVACY_ARG=(--privacy "${STATEVERGE_NYC_LONG_PRIVACY}")
fi

/usr/bin/caffeinate -is "$REPO/.venv/bin/python3" \
  "$REPO/scripts/nyc_auto/nyc_long_daily_build_v1.py" \
  "${PRIVACY_ARG[@]}"
rc=$?

echo "==== $(date '+%Y-%m-%d %H:%M:%S %Z') run_nyc_long_daily done rc=$rc ===="
exit $rc
