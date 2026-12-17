#!/bin/bash
# StateVerge music library supplement — Wave 1 (x3 of audit gap).
# Runs every category SEQUENTIALLY (single Suno browser profile = one job at a time):
#   EN sleep 45 → EN loneliness 24 → EN morning 24 → PD classical +45
# Generation is Playwright browser automation against suno.com (headful, logged-in profile).
set -uo pipefail
cd "$(dirname "$0")"

LOG_DIR="$HOME/StateVerge/data/suno_supplement"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/wave1.log"
EN_ROOT="/Volumes/SV_BACKUP/suno/stateverge_vocal_v2"
# Force the real Playwright browser cache (a sandbox env var may otherwise point
# PLAYWRIGHT_BROWSERS_PATH at a temp cache where chromium isn't installed).
export PLAYWRIGHT_BROWSERS_PATH="$HOME/Library/Caches/ms-playwright"

say() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG"; }

run_en() {
  local cat="$1"
  say "═══ EN supplement: $cat ═══"
  python3 suno_batch_auto.py \
    --prompts-file stateverge_en_supplement_catalog.json \
    --only-category "$cat" \
    --library-root "$EN_ROOT" \
    --no-wait-enter >>"$LOG" 2>&1
  say "── done: $cat (exit $?) ──"
}

say "##### WAVE 1 START #####"

# Rebuild EN supplement catalog (idempotent; ensures latest themes).
python3 build_en_supplement_catalog.py >>"$LOG" 2>&1

run_en en_supp_sleep
run_en en_supp_loneliness
run_en en_supp_morning

say "═══ PD classical (+45 new) ═══"
./generate_public_domain_classic.sh classical >>"$LOG" 2>&1
say "── done: PD classical (exit $?) ──"

say "##### WAVE 1 COMPLETE #####"

# Ingest EN audio into albums_en.json
say "── ingest EN → albums_en.json ──"
python3 ../music_en/build_albums_en.py >>"$LOG" 2>&1
say "── ingest done ──"

say "##### ALL DONE — verify counts next #####"
