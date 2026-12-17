#!/bin/bash
# StateVerge 5 张专辑依次生成（共 100 首，每张 20 首）
set -euo pipefail
cd "$(dirname "$0")"

python3 build_stateverge_albums.py

ALBUMS=(
  james_sv_grace_carries_you
  james_sv_city_lights
  james_sv_still_waters
  fiona_sv_grace_carries_you
  fiona_sv_light_ahead
)

for cat in "${ALBUMS[@]}"; do
  echo ""
  echo "══════════════════════════════════════════════════════"
  echo "  开始专辑: $cat"
  echo "══════════════════════════════════════════════════════"
  ./generate_stateverge_album.sh "$cat"
done

echo ""
echo "全部 5 张专辑任务结束。成品根目录: /Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums/"
