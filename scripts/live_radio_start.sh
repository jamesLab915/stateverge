#!/usr/bin/env bash
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="${REPO}/src:${REPO}${PYTHONPATH:+:$PYTHONPATH}"

if [[ -z "${YOUTUBE_STREAM_KEY:-}" ]]; then
  echo "Missing YOUTUBE_STREAM_KEY for StateVerge Music live stream."
  echo 'Set it first, e.g.: export YOUTUBE_STREAM_KEY="xxxx-xxxx-xxxx-xxxx"'
  echo "Create the live stream in YouTube Studio → StateVerge Music → Go live."
  exit 1
fi

exec python -m stateverge.live_radio.cli start "$@"
