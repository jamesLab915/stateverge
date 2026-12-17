#!/usr/bin/env bash
# Mix StateVerge sleep recipe (SFX + music + original) onto a video. Video stream copied.
set -euo pipefail

VIDEO="${1:?video path}"
SFX="${2:?sfx wav}"
MUSIC="${3:?music wav}"
OUT="${4:?output mp4}"
ORIG_VOL="${ORIG_VOL:-0.10}"
SFX_VOL="${SFX_VOL:-0.70}"
MUSIC_VOL="${MUSIC_VOL:-0.30}"

ffmpeg -hide_banner -nostdin -y \
  -i "$VIDEO" -i "$SFX" -i "$MUSIC" \
  -filter_complex "\
[0:a]volume=${ORIG_VOL}[orig];\
[1:a]aloop=loop=-1:size=2e+09,aresample=48000,aformat=channel_layouts=stereo,volume=${SFX_VOL}[sfx];\
[2:a]aloop=loop=-1:size=2e+09,aresample=48000,aformat=channel_layouts=stereo,volume=${MUSIC_VOL}[mus];\
[orig][sfx][mus]amix=inputs=3:duration=first:dropout_transition=2[aout]" \
  -map 0:v:0 -map "[aout]" \
  -c:v copy -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -movflags +faststart \
  "$OUT"

echo "OK: $OUT"
