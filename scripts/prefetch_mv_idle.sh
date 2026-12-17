#!/usr/bin/env bash
# Idle-time full MV prefetch for StateVerge Music.
# Renders complete review packages (final.mp4 + thumbnail + metadata) when CPU/disk are free.
#
# Default: fill ~2 days publish buffer (6 MVs if schedule_daily_limit=3).
#
# Examples:
#   ./scripts/prefetch_mv_idle.sh              # idle gate + render up to buffer
#   ./scripts/prefetch_mv_idle.sh --dry-run    # plan only
#   ./scripts/prefetch_mv_idle.sh --force --limit 1   # test one MV now
#   ./scripts/prefetch_mv_idle.sh --all        # all pending unpublished tracks

set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PY="${PYTHON:-python3}"
if [[ -x "$ROOT/.venv/bin/python" ]]; then
  PY="$ROOT/.venv/bin/python"
elif [[ -x "$ROOT/.venv-youtube/bin/python" ]]; then
  PY="$ROOT/.venv-youtube/bin/python"
fi

exec "$PY" -m agents.music_channel mv-idle-prefetch "$@"
