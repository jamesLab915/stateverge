#!/usr/bin/env bash
# Nuclear reset: stop all Suno automation, delete browser profile + Playwright cache,
# recreate .venv_suno, reinstall Chromium. Does NOT delete inbox MP3s or queue CSV.
#
# Usage:
#   scripts/seasonal/reset_holiday_suno_browser.sh
# Then log in once:
#   SUNO_HEADLESS=0 .venv_suno/bin/python3 scripts/suno/suno_reauth.py
# Then start generation:
#   HOLIDAY_SONGS_ONLY=1 scripts/seasonal/run_holiday_pipeline.sh
set -euo pipefail

REPO="/Users/ziweizhang/StateVerge"
VENV="$REPO/.venv_suno"
PROFILE="$REPO/data/suno_browser_profile"
PW_CACHE="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"
LOG_DIR="$REPO/data/holiday_albums"

echo "[reset] stop all Suno / holiday automation …"
screen -S stateverge_suno_expand -X quit 2>/dev/null || true
pkill -f "holiday_force_daemon.sh" 2>/dev/null || true
pkill -f "watch_holiday_progress.sh" 2>/dev/null || true
pkill -f "supervise_holiday_suno" 2>/dev/null || true
pkill -f "supervise_both_music_expand" 2>/dev/null || true
pkill -f "expand_both_music_to_300" 2>/dev/null || true
pkill -f "suno_pipeline/generate.py" 2>/dev/null || true
SUNO_KILL_BATCH=1 bash "$REPO/scripts/seasonal/kill_suno_stale.sh" 2>/dev/null || true
sleep 3

echo "[reset] delete browser profile …"
if [[ -d "$PROFILE" ]]; then
  rm -rf "$PROFILE"
  echo "  removed $PROFILE"
fi
mkdir -p "$PROFILE"

echo "[reset] delete Playwright browser cache …"
rm -rf "$PW_CACHE"
echo "  removed $PW_CACHE"

echo "[reset] clear stale locks / pid files …"
rm -f "$LOG_DIR/.suno_supervisor.pid"
rm -f "$LOG_DIR/.holiday_force_daemon.pid"
rm -f "$LOG_DIR/_suno_api_supervisor.pid"
rm -f "$LOG_DIR/_suno_piapi_supervisor.pid"
rm -f "$REPO/scripts/suno/debug_screenshot.png"
rm -f "$REPO/scripts/suno/reauth_*.png"

echo "[reset] recreate .venv_suno + install Playwright Chromium …"
rm -rf "$VENV"
python3 -m venv "$VENV"
"$VENV/bin/pip" install -U pip wheel -q
"$VENV/bin/pip" install -r "$REPO/scripts/suno/requirements.txt" -q
PLAYWRIGHT_BROWSERS_PATH="$PW_CACHE" "$VENV/bin/playwright" install chromium

echo ""
echo "[reset] Done — fresh browser profile + Chromium installed."
echo "  MP3 inbox untouched: /Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/"
echo ""
echo "Next (manual login required once):"
echo "  cd $REPO"
echo "  SUNO_HEADLESS=0 .venv_suno/bin/python3 scripts/suno/suno_reauth.py"
echo ""
echo "Then start holiday song generation (no MV assemble):"
echo "  HOLIDAY_SONGS_ONLY=1 scripts/seasonal/run_holiday_pipeline.sh"
