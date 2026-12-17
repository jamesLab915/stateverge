#!/bin/bash
# StateVerge EN music — gothic worship dark-hymn supplement (8 songs).
# Generation: Playwright browser automation against suno.com (logged-in profile).
set -uo pipefail
cd "$(dirname "$0")"

LOG_DIR="$HOME/StateVerge/data/suno_supplement"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/gothic_worship.log"
EN_ROOT="/Volumes/SV_BACKUP/suno/stateverge_vocal_v2"
PY="${HOME}/StateVerge/.venv_suno/bin/python3"
[[ -x "$PY" ]] || PY="python3"
export PLAYWRIGHT_BROWSERS_PATH="$HOME/Library/Caches/ms-playwright"

say() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG"; }

say "##### GOTHIC WORSHIP SUPPLEMENT START #####"
say "plan: 20 songs/round × 20 rounds = 400 target"
say "python: $PY"

"$PY" build_gothic_worship_catalog.py >>"$LOG" 2>&1
say "── catalog built ──"

say "═══ generate: gothic_worship_unraveling (20×20) ═══"
"$PY" suno_batch_auto.py \
  --prompts-file stateverge_gothic_worship_supplement_catalog.json \
  --only-category gothic_worship_unraveling \
  --library-root "$EN_ROOT" \
  --no-wait-enter >>"$LOG" 2>&1
RC=$?
say "── generate done (exit $RC) ──"

say "── ingest EN → albums_en.json ──"
"$PY" ../music_en/build_albums_en.py >>"$LOG" 2>&1
say "── ingest done ──"

say "##### GOTHIC WORSHIP SUPPLEMENT COMPLETE #####"
ls -la "$EN_ROOT/gothic_worship_unraveling" 2>&1 | tee -a "$LOG"
