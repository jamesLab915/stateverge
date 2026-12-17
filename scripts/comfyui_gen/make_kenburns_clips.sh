#!/bin/bash
set -e
cd /Users/ziweizhang/StateVerge/topics/sanguo_yanyi_intro_cn

DUR=55
FPS=30
FRAMES=$((DUR * FPS))

NAMES=("yellow_turban" "cao_cao" "liu_bei_cottage" "sun_quan_jiangdong" "red_cliffs" "closing_scroll")

for name in "${NAMES[@]}"; do
  echo "=== $name ==="
  ffmpeg -y -hide_banner -loglevel error -loop 1 -i "assets/generated/${name}.png" \
    -vf "scale=3840:2160,zoompan=z='min(zoom+0.0006,1.25)':d=${FRAMES}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1920x1080:fps=${FPS}" \
    -t ${DUR} -c:v libx264 -pix_fmt yuv420p -movflags +faststart \
    "assets/raw/gen_${name}.mp4"
done

ls -la assets/raw/
