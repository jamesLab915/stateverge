#!/bin/zsh
# Start StateVerge Autonomous OS (SAFE mode by default).
set -euo pipefail
REPO="/Users/ziweizhang/StateVerge"
LOGDIR="/Users/ziweizhang/StateVerge_Control_Center/logs"
mkdir -p "$LOGDIR" "$REPO/data/autonomous" "$REPO/data/strategy"

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PYTHONPATH="$REPO/src${PYTHONPATH:+:$PYTHONPATH}"
export LANG="en_US.UTF-8"
export LC_ALL="en_US.UTF-8"

cd "$REPO"
CMD="${1:-once}"

case "$CMD" in
  once|status|init|health|dashboard)
    exec "$REPO/.venv/bin/python3" -m stateverge.autonomous "$CMD"
    ;;
  lineage)
    shift
    exec "$REPO/.venv/bin/python3" -m stateverge.autonomous lineage "$@"
    ;;
  geo-status|geo-health)
    exec "$REPO/.venv/bin/python3" -m stateverge.geo health
    ;;
  geo-scan)
    shift
    exec "$REPO/.venv/bin/python3" -m stateverge.geo scan "$@"
    ;;
  geo-backfill)
    shift
    exec "$REPO/.venv/bin/python3" -m stateverge.geo backfill "$@"
    ;;
  geo-asset)
    shift
    exec "$REPO/.venv/bin/python3" -m stateverge.geo asset "$@"
    ;;
  geo-search)
    shift
    # allow: geo-search "Williamsburg Bridge"
    exec "$REPO/.venv/bin/python3" -m stateverge.geo search "$@"
    ;;
  geo-map)
    shift
    exec "$REPO/.venv/bin/python3" -m stateverge.geo map "$@"
    ;;
  editor)
    shift
    exec "$REPO/.venv/bin/python3" -m stateverge.editor "$@"
    ;;
  editor-test)
    shift
    exec "$REPO/.venv/bin/python3" -m stateverge.editor test "$@"
    ;;
  editor-status)
    exec "$REPO/.venv/bin/python3" -m stateverge.editor status
    ;;
  loop|start)
    exec /usr/bin/caffeinate -is "$REPO/.venv/bin/python3" -m stateverge.autonomous loop --sleep-sec "${2:-120}"
    ;;
  stop)
    pkill -f "stateverge.autonomous loop" 2>/dev/null || true
    echo "stopped autonomous loop (if running)"
    ;;
  *)
    echo "Usage: $0 once|status|init|health|dashboard|lineage|loop|stop|geo-status|geo-health|geo-scan|geo-backfill|geo-asset|geo-search|geo-map|editor|editor-test|editor-status"
    exit 2
    ;;
esac
