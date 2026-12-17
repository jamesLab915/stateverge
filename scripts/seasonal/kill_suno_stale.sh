#!/usr/bin/env bash
# Kill Suno automation browsers and clear profile locks.
#
# Modes (env):
#   SUNO_LOCKS_ONLY=1     — only remove Singleton* lock files, never pkill
#   SUNO_KILL_BATCH=1     — also stop suno_batch / supervisor scripts
#
# When suno_batch_auto.py is running and SUNO_KILL_BATCH=0, never pkill Chrome.
set -euo pipefail
REPO="${REPO:-/Users/ziweizhang/StateVerge}"
PROFILE="$REPO/data/suno_browser_profile"

if [[ "${SUNO_LOCKS_ONLY:-0}" == "1" ]]; then
  rm -f "$PROFILE/SingletonLock" "$PROFILE/SingletonCookie" "$PROFILE/SingletonSocket"
  echo "[kill_suno_stale] locks only $(date '+%H:%M:%S')"
  exit 0
fi

if [[ "${SUNO_KILL_BATCH:-0}" == "1" ]]; then
  pkill -f "suno_batch_auto.py" 2>/dev/null || true
  pkill -f "supervise_holiday_suno.sh" 2>/dev/null || true
  pkill -f "run_all_holiday_suno.sh" 2>/dev/null || true
  pkill -f "supervise_holiday_suno_api.sh" 2>/dev/null || true
  pkill -f "suno_pipeline/generate.py" 2>/dev/null || true
fi

# Batch 正在跑时只清锁，不杀浏览器（页面必须保持用于生成/下载）
if [[ "${SUNO_KILL_BATCH:-0}" != "1" ]] && pgrep -f "suno_batch_auto.py" >/dev/null 2>&1; then
  rm -f "$PROFILE/SingletonLock" "$PROFILE/SingletonCookie" "$PROFILE/SingletonSocket"
  echo "[kill_suno_stale] batch active — locks only $(date '+%H:%M:%S')"
  exit 0
fi

pkill -f "user-data-dir=.*suno_browser_profile" 2>/dev/null || true
pkill -f "chrome-headless-shell.*suno_browser_profile" 2>/dev/null || true
pkill -f "Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing" 2>/dev/null || true
# System Chrome (SUNO_CHANNEL=chrome)
pkill -f "Google Chrome.*suno_browser_profile" 2>/dev/null || true

sleep 2
rm -f "$PROFILE/SingletonLock" "$PROFILE/SingletonCookie" "$PROFILE/SingletonSocket"
echo "[kill_suno_stale] done $(date '+%H:%M:%S') batch=${SUNO_KILL_BATCH:-0}"
