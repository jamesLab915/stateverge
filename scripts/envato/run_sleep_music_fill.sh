#!/usr/bin/env bash
# Sleep music: manifest queue + single browser session (envato_dl v2).
set -euo pipefail
cd "$(dirname "$0")"
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"
LOG=/tmp/envato_dl_sleep_music.log

echo "=== envato_dl sleep_music $(date) ===" | tee "$LOG"
python3 envato_dl.py manifest build --pack sleep_music | tee -a "$LOG"
if [[ -f manifests/sleep_music_extra.json ]]; then
  python3 envato_dl.py manifest merge --pack sleep_music --file manifests/sleep_music_extra.json | tee -a "$LOG"
fi
python3 envato_dl.py status --pack sleep_music | tee -a "$LOG"
python3 envato_dl.py run --pack sleep_music </dev/null 2>&1 | tee -a "$LOG"
echo "=== done $(date) ===" | tee -a "$LOG"
