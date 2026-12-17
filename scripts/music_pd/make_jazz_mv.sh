#!/bin/bash
# ============================================================
# StateVerge — Jazz MV 自动生成脚本
# sunset Manhattan 固定机位 + 全部 jazz 音乐（每首仅 v1 单版本）+ 水印 + 鸡汤文
# 若曾生成过 v1/v2 双版本，先运行：bash scripts/music_pd/dedupe_jazz_audio.sh
# 在 Mac 本地运行：bash scripts/music_pd/make_jazz_mv.sh
# 依赖：ffmpeg（brew install ffmpeg）
# ============================================================

set -euo pipefail

# ───── 配置区（按需修改）─────
VIDEO="${VIDEO:-/Volumes/SV_CACHE/素材/2026_05_19_20_10_07_IMG_2584.MOV}"
JAZZ_DIR="${JAZZ_DIR:-/Volumes/SV_BACKUP/suno/stateverge_public_domain_classic/jazz}"
OUTPUT_DIR="${OUTPUT_DIR:-$HOME/Desktop/SV_output}"
OUTPUT="${OUTPUT:-$OUTPUT_DIR/Jazz_Sunset_Manhattan.mp4}"

ORIG_VOLUME="${ORIG_VOLUME:-0.10}"
WATERMARK_TEXT="${WATERMARK_TEXT:-JAZZ}"
TARGET_DURATION="${TARGET_DURATION:-0}"

QUOTES=(
  "The city never sleeps, and neither does the music."
  "Golden hour belongs to those who listen."
  "Manhattan at dusk — a standard played in blue."
  "In the spaces between the notes, the city breathes."
)

FONT="/System/Library/Fonts/Supplemental/Georgia.ttf"
FONT_BOLD="/System/Library/Fonts/Supplemental/Georgia Bold.ttf"

command -v ffmpeg >/dev/null 2>&1 || { echo "❌ 未安装 ffmpeg。运行：brew install ffmpeg"; exit 1; }
[ -f "$VIDEO" ] || { echo "❌ 找不到视频：$VIDEO"; exit 1; }
[ -d "$JAZZ_DIR" ] || { echo "❌ 找不到 jazz 文件夹：$JAZZ_DIR"; exit 1; }
mkdir -p "$OUTPUT_DIR"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

echo "════════════════════════════════════════"
echo "  StateVerge Jazz MV 生成"
echo "════════════════════════════════════════"

echo "▶ 步骤1：扫描 jazz 音频..."
> "$TMP/playlist.txt"
AUDIO_COUNT=0
while IFS= read -r f; do
  echo "file '$f'" >> "$TMP/playlist.txt"
  AUDIO_COUNT=$((AUDIO_COUNT + 1))
done < <(
  find "$JAZZ_DIR" -maxdepth 1 -type f \( -iname "*.mp3" -o -iname "*.wav" -o -iname "*.m4a" \) \
    ! -name '._*' | sort
)

[ "$AUDIO_COUNT" -eq 0 ] && { echo "❌ jazz 文件夹里没有音频文件"; exit 1; }
echo "  找到 $AUDIO_COUNT 个 jazz 音频"

echo "▶ 步骤2：拼接音频..."
ffmpeg -y -f concat -safe 0 -i "$TMP/playlist.txt" \
  -c:a aac -b:a 256k "$TMP/jazz_full.m4a"

AUDIO_DUR=$(ffprobe -v error -show_entries format=duration \
  -of default=noprint_wrappers=1:nokey=1 "$TMP/jazz_full.m4a")
AUDIO_DUR_INT=${AUDIO_DUR%.*}
MINS=$((AUDIO_DUR_INT / 60))
SECS=$((AUDIO_DUR_INT % 60))
echo "  音频总长：${MINS}分${SECS}秒"

if [ "$TARGET_DURATION" -gt 0 ]; then
  FINAL_DUR=$TARGET_DURATION
  echo "▶ 步骤3：循环音频至目标时长 ${TARGET_DURATION}秒..."
  ffmpeg -y -stream_loop -1 -i "$TMP/jazz_full.m4a" -t "$FINAL_DUR" \
    -c:a aac -b:a 256k "$TMP/jazz_final.m4a"
else
  FINAL_DUR=$AUDIO_DUR_INT
  cp "$TMP/jazz_full.m4a" "$TMP/jazz_final.m4a"
  echo "▶ 步骤3：使用音频自然时长 ${MINS}分${SECS}秒"
fi

echo "▶ 步骤4：构建鸡汤文时间轴..."
QUOTE_COUNT=${#QUOTES[@]}
MID_START=$((FINAL_DUR * 30 / 100))
MID_END=$((FINAL_DUR * 70 / 100))
MID_SPAN=$((MID_END - MID_START))
SLOT=$((MID_SPAN / QUOTE_COUNT))

QUOTE_FILTER=""
idx=0
for q in "${QUOTES[@]}"; do
  start=$((MID_START + idx * SLOT))
  end=$((start + 8))
  safe_q=$(printf '%s' "$q" | sed "s/'/\\\\\\\\'/g" | sed 's/:/\\:/g')
  QUOTE_FILTER="${QUOTE_FILTER},drawtext=fontfile='${FONT}':text='${safe_q}':fontcolor=white@0.92:fontsize=42:x=(w-text_w)/2:y=h-180:box=1:boxcolor=black@0.35:boxborderw=20:enable='between(t,${start},${end})':alpha='if(lt(t-${start},1),t-${start},if(lt(${end}-t,1),${end}-t,1))'"
  idx=$((idx + 1))
done

echo "▶ 步骤5：合成视频（循环画面+降原声+混音+水印+鸡汤文）..."
echo "  这一步较慢，请耐心等待..."

ffmpeg -y \
  -stream_loop -1 -i "$VIDEO" \
  -i "$TMP/jazz_final.m4a" \
  -filter_complex "
    [0:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1[vbase];
    [vbase]drawtext=fontfile='${FONT_BOLD}':text='${WATERMARK_TEXT}':fontcolor=white@0.55:fontsize=48:x=w-text_w-50:y=50:shadowcolor=black@0.4:shadowx=2:shadowy=2[vwm];
    [vwm]${QUOTE_FILTER:1}[vout];
    [0:a]volume=${ORIG_VOLUME}[orig];
    [1:a]volume=1.0[music];
    [music][orig]amix=inputs=2:duration=first:dropout_transition=0[aout]
  " \
  -map "[vout]" -map "[aout]" \
  -t "$FINAL_DUR" \
  -c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p \
  -c:a aac -b:a 256k \
  -movflags +faststart \
  "$OUTPUT"

echo ""
echo "════════════════════════════════════════"
echo "✅ 完成！"
echo "  输出：$OUTPUT"
echo "  时长：${MINS}分${SECS}秒（${AUDIO_COUNT} 首 jazz）"
echo "════════════════════════════════════════"
