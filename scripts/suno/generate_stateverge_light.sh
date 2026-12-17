#!/bin/bash
# StateVerge Light — single style album (target 20 songs).
# Usage: ./generate_stateverge_light.sh sv_light_signature
set -euo pipefail
cd "$(dirname "$0")"

CATEGORY="${1:-}"
if [ -z "$CATEGORY" ]; then
  echo "用法: $0 <style_category>"
  echo ""
  echo "StateVerge Light 风格 (各 20 首):"
  echo "  sv_light_signature"
  echo "  sv_light_manhattan_night"
  echo "  sv_light_ocean_healing"
  echo "  sv_light_faith_inspired"
  echo "  sv_light_cinematic_power"
  echo "  sv_light_rainy_window"
  echo "  sv_light_nyc_sunrise"
  echo "  sv_light_ferry_journey"
  echo "  sv_light_city_lights_worship"
  echo "  sv_light_piano_instrumental"
  exit 1
fi

ROOT="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums/stateverge_light"
OUT="${ROOT}/${CATEGORY}"
mkdir -p "$OUT"

python3 build_stateverge_light_batch.py >/dev/null

EXISTING=$(find "$OUT" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
echo "风格: $CATEGORY (StateVerge Light)"
echo "目录: $OUT"
echo "已有: ${EXISTING} 首  目标: 20 首"
echo ""

python3 suno_batch_auto.py \
  --prompts-file stateverge_light_albums.json \
  --only-category "$CATEGORY" \
  --library-root "$OUT" \
  --no-wait-enter
