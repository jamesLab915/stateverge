#!/bin/bash
# StateVerge EN music — Sia-style supplement (4 风格 albums x 10 = 40 songs).
# Sequential (single Suno browser profile = one job at a time):
#   sia_strength 10 → sia_hope 10 → sia_healing 10 → sia_anxiety 10
# Generation is Playwright browser automation against suno.com (logged-in profile).
set -uo pipefail
cd "$(dirname "$0")"

LOG_DIR="$HOME/StateVerge/data/suno_supplement"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/sia.log"
EN_ROOT="/Volumes/SV_BACKUP/suno/stateverge_vocal_v2"
# Force the real Playwright browser cache (a sandbox env var may otherwise point
# PLAYWRIGHT_BROWSERS_PATH at a temp cache where chromium isn't installed).
export PLAYWRIGHT_BROWSERS_PATH="$HOME/Library/Caches/ms-playwright"

say() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG"; }

run_cat() {
  local cat="$1"
  say "═══ Sia supplement: $cat ═══"
  python3 suno_batch_auto.py \
    --prompts-file stateverge_sia_supplement_catalog.json \
    --only-category "$cat" \
    --library-root "$EN_ROOT" \
    --no-wait-enter >>"$LOG" 2>&1
  say "── done: $cat (exit $?) ──"
}

say "##### SIA SUPPLEMENT START #####"

# Rebuild catalog + register taxonomy (idempotent; ensures latest themes).
python3 build_sia_supplement_catalog.py >>"$LOG" 2>&1

run_cat sia_strength
run_cat sia_hope
run_cat sia_healing
run_cat sia_anxiety

say "##### SIA GENERATION COMPLETE #####"

# Ingest EN audio into albums_en.json (picks up the new sia_* folders).
say "── ingest EN → albums_en.json ──"
python3 ../music_en/build_albums_en.py >>"$LOG" 2>&1
say "── ingest done — verify counts next ──"
