#!/usr/bin/env bash
# Run Suno batch generation for all holidays that are not yet complete.
# Skips variants already at 24/24 mp3. Runs one holiday at a time (browser lock).
#
# Usage:
#   scripts/seasonal/run_all_holiday_suno.sh              # all pending
#   scripts/seasonal/run_all_holiday_suno.sh easter halloween  # subset
set -uo pipefail

REPO="/Users/ziweizhang/StateVerge"
INBOX="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno"
LOG="$REPO/data/holiday_albums/_suno_master.log"
PY="$REPO/.venv_audio/bin/python3"
export SUNO_HEADLESS="${SUNO_HEADLESS:-0}"
export PYTHONUNBUFFERED=1
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"

mkdir -p "$(dirname "$LOG")"

ALL_HOLIDAYS=(christmas easter halloween thanksgiving new_year valentines summer autumn independence_day winter worship_seasonal)
FAILED=0

if [[ $# -gt 0 ]]; then
  HOLIDAYS=("$@")
else
  HOLIDAYS=("${ALL_HOLIDAYS[@]}")
fi

holiday_done() {
  local hk="$1"
  local pending=0
  local got_slugs=0
  while IFS= read -r slug; do
    [[ -z "$slug" ]] && continue
    got_slugs=$((got_slugs + 1))
    local n
    n=$(find "$INBOX/$slug" -maxdepth 1 -name '*.mp3' 2>/dev/null | wc -l | tr -d ' ')
    if [[ "$n" -lt 24 ]]; then pending=$((pending + 1)); fi
  done < <("$PY" - 2>/dev/null <<PY
import sys
sys.path.insert(0, "$REPO")
from agents.holiday_albums.spec import load_config
cfg = load_config()
for vk in cfg.variant_keys("$hk"):
    print(cfg.get_variant("$hk", vk).slug)
PY
)
  # If Python failed and returned no slugs, treat as NOT done (don't skip)
  if [[ "$got_slugs" -eq 0 ]]; then return 1; fi
  [[ "$pending" -eq 0 ]]
}

echo "[master] $(date '+%Y-%m-%d %H:%M:%S') starting suno master queue" | tee -a "$LOG"
for hk in "${HOLIDAYS[@]}"; do
  if holiday_done "$hk"; then
    echo "[master] SKIP $hk (all variants 24/24)" | tee -a "$LOG"
    continue
  fi
  echo "[master] $(date '+%H:%M:%S') BEGIN $hk" | tee -a "$LOG"
  if ! "$REPO/scripts/suno/run_holiday_suno.sh" "$hk" --no-wait-enter >>"$LOG" 2>&1; then
    echo "[master] WARN $hk exited non-zero" | tee -a "$LOG"
    FAILED=$((FAILED + 1))
  fi
  echo "[master] $(date '+%H:%M:%S') END $hk" | tee -a "$LOG"
  # refresh catalog after each holiday
  "$PY" "$REPO/scripts/seasonal/align_holiday_inbox_manifest.py" --all-complete --local-only --skip-register >>"$LOG" 2>&1 || true
  "$PY" "$REPO/scripts/music_library/register_holiday_albums.py" >>"$LOG" 2>&1 || true
  "$PY" "$REPO/scripts/music_en/build_en_title_manifest.py" >>"$LOG" 2>&1 || true
  "$PY" "$REPO/scripts/seasonal/dedup_holiday_inbox.py" >>"$LOG" 2>&1 || true
  "$REPO/scripts/seasonal/build_holiday_suno_playlists.sh" >>"$LOG" 2>&1 || true
done
PENDING=$("$PY" "$REPO/scripts/seasonal/holiday_pending_count.py" 2>/dev/null | sed -n 's/^pending_variants=//p')
PENDING="${PENDING:-33}"
echo "[master] $(date '+%Y-%m-%d %H:%M:%S') queue finished pending_variants=$PENDING failed_holidays=$FAILED" | tee -a "$LOG"
[[ "$PENDING" -eq 0 ]] && exit 0
exit 1
