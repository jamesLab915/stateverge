#!/bin/bash
# StateVerge v2 — 前台下载（提交顺序旧→新，workspace 最新在上）
set -euo pipefail
cd "$(dirname "$0")"

ROOT="/Volumes/SV_BACKUP/suno/stateverge_vocal_v2"
mkdir -p "$ROOT"

# bulk-submit 顺序: james_grace → city → still → fiona_grace → fiona_light（最新在上）
PLAN="fiona_sv_v2_light_ahead:20:0,fiona_sv_v2_grace_carries_you:20:20,james_sv_v2_still_waters:20:40,james_sv_v2_city_lights:20:60,james_sv_v2_grace_carries_you:20:80"

echo "══════════════════════════════════════════════════════"
echo "  StateVerge v2 前台下载（最多 100 首 · 5 专辑）"
echo "══════════════════════════════════════════════════════"
echo "根目录: $ROOT"
echo ""
echo "⚠️  请保持弹出的 Chromium 窗口在前台可见"
echo ""

python3 suno_download_pending.py \
  --library-root "$ROOT" \
  --plan "$PLAN" \
  --no-prompt

echo ""
echo "各专辑进度:"
for d in fiona_sv_v2_light_ahead fiona_sv_v2_grace_carries_you james_sv_v2_still_waters james_sv_v2_city_lights james_sv_v2_grace_carries_you; do
  n=$(find "$ROOT/$d" -maxdepth 1 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
  echo "  $d: ${n}/20  →  $ROOT/$d"
done
TOTAL=$(find "$ROOT" -maxdepth 2 -type f \( -iname '*.mp3' -o -iname '*.wav' \) ! -name '._*' 2>/dev/null | wc -l | tr -d ' ')
echo ""
echo "✅ v2 当前合计: ${TOTAL} 首"
