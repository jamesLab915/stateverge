#!/usr/bin/env bash
# Build Suno Library playlists per StateVerge style (logged-in browser profile required).
set -euo pipefail
cd "$(dirname "$0")"
python3 suno_playlist_builder.py --fix-all --headless "$@"
