#!/usr/bin/env bash
# Launch the pipeline. All arguments are passed through to the watcher CLI.
#   ./run.sh                  # watch the queue (default)
#   ./run.sh --batch          # process current queue, then exit
#   ./run.sh --once clip.mp4  # process a single file
#   ./run.sh --dry-run --batch
#   ./run.sh --resume --watch

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

if [[ -d .venv ]]; then
  # shellcheck disable=SC1091
  source .venv/bin/activate
fi

exec python -m src.watcher "$@"
