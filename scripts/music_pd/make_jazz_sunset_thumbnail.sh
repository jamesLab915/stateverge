#!/bin/bash
# Generate YouTube thumbnail for Jazz Sunset compilation (1280x720)
set -euo pipefail

VIDEO="${VIDEO:-$HOME/Desktop/SV_output/Jazz_Sunset_Manhattan.mp4}"
OUT_DIR="${OUT_DIR:-$HOME/Desktop/SV_output}"
BASE="$OUT_DIR/Jazz_Sunset_Manhattan_thumb_base.jpg"
THUMB="$OUT_DIR/Jazz_Sunset_Manhattan_thumbnail.jpg"
FONT_BOLD="/System/Library/Fonts/Supplemental/Georgia Bold.ttf"
FONT="/System/Library/Fonts/Supplemental/Georgia.ttf"

[ -f "$VIDEO" ] || { echo "Missing video: $VIDEO"; exit 1; }
mkdir -p "$OUT_DIR"

ffmpeg -y -ss 45 -i "$VIDEO" -vframes 1 -update 1 -q:v 2 "$BASE"
ffmpeg -y -i "$BASE" -vf "
  scale=1280:720,
  drawbox=x=0:y=0:w=iw:h=ih:color=black@0.25:t=fill,
  drawtext=fontfile='${FONT_BOLD}':text='MANHATTAN SUNSET JAZZ':fontcolor=white:fontsize=58:x=(w-text_w)/2:y=h*0.62:shadowcolor=black@0.6:shadowx=2:shadowy=2,
  drawtext=fontfile='${FONT}':text='1 HR 23 MIN · INSTRUMENTAL · NYC 4K':fontcolor=white@0.95:fontsize=34:x=(w-text_w)/2:y=h*0.72:shadowcolor=black@0.5:shadowx=1:shadowy=1,
  drawtext=fontfile='${FONT}':text='StateVerge Public Domain Classic':fontcolor=white@0.75:fontsize=26:x=(w-text_w)/2:y=h*0.80
" -update 1 -q:v 2 "$THUMB"

echo "Thumbnail → $THUMB"
