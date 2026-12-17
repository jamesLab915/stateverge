#!/bin/bash
# Deep Sleep 长循环音频生成 — 交叉淡化拼接 + 循环到目标时长
# 把 Suno 下载的多个 sleep 片段放进 SLEEP_DIR，运行: bash make_sleep_loop.sh
set -euo pipefail

SLEEP_DIR="${SLEEP_DIR:-/Volumes/SV_BACKUP/suno/sleep_piano}"   # sleep 音频文件夹
OUT="${OUT:-$HOME/Desktop/sleep_loop_${TARGET_HOURS:-3}hr.m4a}"
TARGET_HOURS="${TARGET_HOURS:-3}"                                # 目标时长（小时）
CROSSFADE="${CROSSFADE:-4}"                                      # 片段间交叉淡化秒数

command -v ffmpeg >/dev/null 2>&1 || { echo "需先装 ffmpeg: brew install ffmpeg"; exit 1; }
command -v ffprobe >/dev/null 2>&1 || { echo "需先装 ffmpeg(含 ffprobe)"; exit 1; }
[ -d "$SLEEP_DIR" ] || { echo "文件夹不存在: $SLEEP_DIR"; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# 扫描音频（忽略 macOS ._ 资源文件）
files=()
while IFS= read -r f; do
  [ "$(basename "$f")" = "._$(basename "$f" | sed 's/^\._//')" ] && continue
  case "$(basename "$f")" in ._*) continue;; esac
  files+=("$f")
done < <(find "$SLEEP_DIR" -type f \( -iname "*.mp3" -o -iname "*.wav" -o -iname "*.m4a" \) | sort)
[ ${#files[@]} -eq 0 ] && { echo "文件夹里没有音频"; exit 1; }
echo "找到 ${#files[@]} 个 sleep 音频"

# 用交叉淡化依次拼接所有片段（无接缝）
cp "${files[0]}" "$TMP/acc.m4a"
for ((i=1; i<${#files[@]}; i++)); do
  ffmpeg -y -i "$TMP/acc.m4a" -i "${files[$i]}" \
    -filter_complex "[0][1]acrossfade=d=${CROSSFADE}:c1=tri:c2=tri" \
    -c:a aac -b:a 256k "$TMP/next.m4a" 2>/dev/null
  mv "$TMP/next.m4a" "$TMP/acc.m4a"
  echo "  拼接 $((i+1))/${#files[@]}"
done

BASE_DUR="$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "$TMP/acc.m4a")"
TARGET_SEC=$((TARGET_HOURS*3600))
echo "单轮长度 ${BASE_DUR}秒，循环至 ${TARGET_SEC}秒"

# 循环填充到目标时长
mkdir -p "$(dirname "$OUT")"
ffmpeg -y -stream_loop -1 -i "$TMP/acc.m4a" -t "$TARGET_SEC" -c:a aac -b:a 256k "$OUT" 2>/dev/null

echo "✅ 完成: $OUT"
