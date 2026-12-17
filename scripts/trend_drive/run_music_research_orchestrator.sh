#!/bin/bash
# Daily YouTube music research → all channel briefs → production dispatch
set -euo pipefail
REPO="${STATEVERGE_REPO:-$HOME/StateVerge}"
PY="${REPO}/.venv/bin/python3"
if [[ ! -x "$PY" ]]; then PY=python3; fi
cd "$REPO"
exec "$PY" scripts/trend_drive/run_pipeline.py research-orchestrate \
  --render-limit "${RENDER_LIMIT:-1}" \
  "$@"
