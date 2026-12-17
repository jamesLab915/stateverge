#!/usr/bin/env bash
# Idle-time lyrics ASR prefetch for StateVerge Music (medium model).
# Run manually or via cron/launchd when the machine is free.
#
# Default: cache ~2 days of upcoming MVs (see lyrics_asr_prefetch_days in config).
# Entire library:  ./scripts/prefetch_lyrics_asr_idle.sh --all

set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PY="${PYTHON:-python3}"
if [[ -x "$ROOT/.venv/bin/python" ]]; then
  PY="$ROOT/.venv/bin/python"
elif [[ -x "$ROOT/.venv-youtube/bin/python" ]]; then
  PY="$ROOT/.venv-youtube/bin/python"
fi

exec "$PY" -m agents.music_channel lyrics-asr-prefetch "$@"
