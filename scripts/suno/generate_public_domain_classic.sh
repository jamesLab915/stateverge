#!/bin/bash
# StateVerge Music · Public Domain Classic — generate one style folder via Suno
# Usage: ./generate_public_domain_classic.sh classical|hymn|folk|jazz
set -euo pipefail
cd "$(dirname "$0")"

STYLE="${1:-classical}"
case "$STYLE" in
  classical|hymn|folk|jazz) ;;
  sv_pd_classic_*) STYLE="${STYLE#sv_pd_classic_}" ;;  # legacy alias
  *) echo "Usage: $0 classical|hymn|folk|jazz" >&2; exit 1 ;;
esac

ROOT="/Volumes/SV_BACKUP/suno/stateverge_public_domain_classic"
FALLBACK="/Volumes/SV_CACHE/suno/stateverge_public_domain_classic"

pick_audio_base() {
  local style="${1:-classical}"
  local backup="$ROOT/$style"
  local cache="$FALLBACK/$style"
  local backup_n=0 cache_n=0
  if [ -d "/Volumes/SV_BACKUP" ]; then
    mkdir -p "$ROOT" 2>/dev/null || true
    backup_n=$(find "$backup" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
  fi
  mkdir -p "$FALLBACK" 2>/dev/null || true
  cache_n=$(find "$cache" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')

  if [ -d "/Volumes/SV_BACKUP" ] && mkdir -p "$ROOT" 2>/dev/null; then
    if [ "$cache_n" -gt "$backup_n" ]; then
      echo "Migrating $cache_n files from CACHE → BACKUP for $style" >&2
      cp -n "$cache"/*.{mp3,wav} "$backup"/ 2>/dev/null || true
    fi
    echo "$ROOT"
  else
    echo "$FALLBACK"
  fi
}

export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"

python3 ../../stateverge-music-library/scripts/migrate_series.py
python3 ../../stateverge-music-library/scripts/build_pd_classic_catalog.py

BASE="$(pick_audio_base "$STYLE")"
OUT="${BASE}/${STYLE}"
mkdir -p "$OUT"

EXISTING=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
TARGET=$(python3 -c "
import json
from pathlib import Path
cat=json.loads(Path('stateverge_public_domain_classic_catalog.json').read_text())
for a in cat:
    if a['category']=='$STYLE':
        print(a.get('target',10)); break
else:
    print(10)
")

echo "Series: StateVerge Music · Public Domain Classic"
echo "Style:  $STYLE"
echo "Dir:    $OUT"
echo "已有:   ${EXISTING} 首  目标: ${TARGET} 首"
echo ""

python3 suno_batch_auto.py \
  --prompts-file stateverge_public_domain_classic_catalog.json \
  --only-category "$STYLE" \
  --library-root "$OUT" \
  --no-wait-enter
