#!/usr/bin/env bash
# Clean reinstall: holiday Suno UI download (Playwright + suno_batch_auto.py).
# Does NOT delete inbox MP3s, queue CSV, or browser login profile.
#
# Usage:
#   scripts/seasonal/install_holiday_suno_ui.sh
#   scripts/seasonal/run_holiday_pipeline.sh
set -euo pipefail

REPO="/Users/ziweizhang/StateVerge"
VENV="$REPO/.venv_suno"
PROFILE="$REPO/data/suno_browser_profile"

echo "[install] stop suno / piapi processes …"
pkill -f "supervise_holiday_suno_piapi" 2>/dev/null || true
pkill -f "supervise_holiday_suno_api" 2>/dev/null || true
pkill -f "suno_pipeline/generate.py" 2>/dev/null || true
SUNO_KILL_BATCH=1 bash "$REPO/scripts/seasonal/kill_suno_stale.sh" 2>/dev/null || true
sleep 2

echo "[install] recreate .venv_suno …"
rm -rf "$VENV"
python3 -m venv "$VENV"
"$VENV/bin/pip" install -U pip wheel
"$VENV/bin/pip" install -r "$REPO/scripts/suno/requirements.txt"
PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}" \
  "$VENV/bin/playwright" install chromium

rm -f "$PROFILE/SingletonLock" "$PROFILE/SingletonCookie" "$PROFILE/SingletonSocket"
rm -f "$REPO/data/holiday_albums/.suno_supervisor.pid"
rm -f "$REPO/data/holiday_albums/_suno_piapi_supervisor.pid"

echo "[install] smoke: login check …"
if ! PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}" \
  SUNO_HEADLESS=1 "$VENV/bin/python3" - <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, str(Path("scripts/suno")))
from suno_batch_auto import SunoSession, _is_logged_in
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    s = SunoSession(p)
    ok = _is_logged_in(s.page)
    s.close()
raise SystemExit(0 if ok else 2)
PY
then
  echo "[install] WARN: Suno 未登录 — 运行: .venv_suno/bin/python3 scripts/suno/suno_reauth.py"
else
  echo "[install] OK: browser profile logged in"
fi

echo ""
echo "Done. Start pipeline:"
echo "  scripts/seasonal/run_holiday_pipeline.sh"
echo "Logs:"
echo "  tail -f data/holiday_albums/_suno_master.log"
