#!/bin/bash
# StateVerge Light — all 10 styles × 20 songs (200 total).
# Usage: ./generate_stateverge_light_all.sh
set -euo pipefail
cd "$(dirname "$0")"

ROOT="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums/stateverge_light"
mkdir -p "$ROOT"

python3 build_stateverge_light_batch.py

CATEGORIES=(
  sv_light_signature
  sv_light_manhattan_night
  sv_light_ocean_healing
  sv_light_faith_inspired
  sv_light_cinematic_power
  sv_light_rainy_window
  sv_light_nyc_sunrise
  sv_light_ferry_journey
  sv_light_city_lights_worship
  sv_light_piano_instrumental
)

for cat in "${CATEGORIES[@]}"; do
  mkdir -p "${ROOT}/${cat}"
done

echo ""
echo "开始批量生成 10 风格 × 20 首 = 200 首"
echo "输出根目录: $ROOT"
echo ""

python3 suno_batch_auto.py \
  --prompts-file stateverge_light_albums.json \
  --library-root "$ROOT" \
  --no-wait-enter
