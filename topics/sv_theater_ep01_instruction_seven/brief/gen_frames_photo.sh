#!/bin/bash
# Generate the 10 keyframes for the EP01 opening test cut (A plan, stills + Ken Burns).
set -u
cd /Users/ziweizhang/StateVerge
T=topics/sv_theater_ep01_instruction_seven

NEG="cartoon, anime, illustration, painting, drawing, 3d render, cgi, text, watermark, logo, signature, caption, low quality, blurry, jpeg artifacts, deformed hands, extra fingers, oversaturated, hdr, neon, teal and orange, dramatic rim lighting, lens flare, fantasy, horror, glamour, smiling"

while IFS=$'\t' read -r id dur prompt; do
  [ -z "${id:-}" ] && continue
  out="$T/assets/generated/${id}.png"
  if [ -f "$out" ]; then echo "[skip] $id exists"; continue; fi
  echo "=== $id ==="
  python3 scripts/comfyui_gen/generate_scene_image.py \
    --prompt "$prompt" --negative "$NEG" \
    --out "$out" --width 1344 --height 768 --steps 30 --cfg 6.5 \
    || echo "[FAIL] $id"
done < "$T/brief/shotlist_photo.tsv"

echo "=== DONE ==="
ls -la "$T/assets/generated/"
