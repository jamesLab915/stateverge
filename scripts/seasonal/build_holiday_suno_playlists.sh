#!/usr/bin/env bash
# Create/update one Suno Library playlist per holiday variant (by manifest title).
#
# Usage:
#   scripts/seasonal/build_holiday_suno_playlists.sh
#   scripts/seasonal/build_holiday_suno_playlists.sh --only-category christmas_b_gospel_pop
#   scripts/seasonal/build_holiday_suno_playlists.sh --dry-run
set -uo pipefail

REPO="/Users/ziweizhang/StateVerge"
VENV="$REPO/.venv_suno"
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"
export SUNO_HEADLESS="${SUNO_HEADLESS:-0}"
export PYTHONUNBUFFERED=1

if [[ ! -x "$VENV/bin/python3" ]]; then
  echo "Missing $VENV — run: scripts/seasonal/install_holiday_suno_ui.sh"
  exit 1
fi

if pgrep -f "suno_batch_auto.py" >/dev/null 2>&1; then
  echo "[playlist] skip — suno_batch_auto active (same browser profile)"
  exit 0
fi

exec "$VENV/bin/python3" "$REPO/scripts/suno/holiday_playlist_sync.py" "$@"
