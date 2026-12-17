#!/usr/bin/env bash
# Drive Suno generation for holiday-album variants using suno_batch_auto.py.
# Songs land in /Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/<category>/<category>_NNN.ext,
# which is exactly what `holiday_albums.cli assemble --songs-dir ...` expects.
#
# Usage:
#   scripts/suno/run_holiday_suno.sh christmas [extra args...]
#   scripts/suno/run_holiday_suno.sh christmas --only-category christmas_c_solo_piano_ambient
#   scripts/suno/run_holiday_suno.sh christmas --submit-only
#
# Requires a logged-in Suno session in data/suno_browser_profile (login once,
# headful, then it persists). Default is headful; set SUNO_HEADLESS=1 for headless.
set -euo pipefail

REPO="/Users/ziweizhang/StateVerge"
HOLIDAY="${1:?usage: run_holiday_suno.sh <holiday> [extra args]}"
shift || true

PROMPTS="$REPO/data/holiday_albums/$HOLIDAY/${HOLIDAY}_suno_prompts.json"
if [[ ! -f "$PROMPTS" ]]; then
  echo "Prompts file missing: $PROMPTS"
  echo "Generate it first: .venv_audio/bin/python3 -m agents.holiday_albums.cli suno-prompts --holiday $HOLIDAY"
  exit 1
fi

export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"
export SUNO_HEADLESS="${SUNO_HEADLESS:-0}"
export SUNO_UI_ONLY="${SUNO_UI_ONLY:-1}"
export SUNO_CHANNEL="${SUNO_CHANNEL:-chrome}"

exec "$REPO/.venv_suno/bin/python3" "$REPO/scripts/suno/suno_batch_auto.py" \
  --prompts-file "$PROMPTS" \
  --library-root "/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno" \
  "$@"
