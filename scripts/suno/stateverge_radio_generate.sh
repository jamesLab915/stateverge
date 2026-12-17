#!/bin/zsh
# StateVerge Radio — 交互式生成（输入数量，仅提交不下载）
set -euo pipefail
cd "$(dirname "$0")"

ROOT="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/03_vocal_albums"
PROMPTS=".stateverge_radio_run.json"
mkdir -p "$ROOT"

echo ""
echo "══════════════════════════════════════════════════════"
echo "  StateVerge Radio · 生成"
echo "══════════════════════════════════════════════════════"
echo "输出: $ROOT"
echo ""

python3 make_radio_prompts.py --out "$PROMPTS"

N_ALBUMS="$(python3 -c "import json; d=json.load(open('$PROMPTS')); print(len(d))")"
if [[ "$N_ALBUMS" -gt 1 ]]; then
  MODE="--bulk-submit"
  echo ""
  echo "模式: ${N_ALBUMS} 张专辑一次性提交 → 统一等待（不下载）"
else
  MODE="--submit-only"
  CAT="$(python3 -c "import json; d=json.load(open('$PROMPTS')); print(d[0]['category'])")"
  echo ""
  echo "模式: 单专辑 $CAT（提交+等待，不下载）"
fi

echo "⚠️  请保持 Chromium 窗口可见"
read -r "?按 Enter 开始生成 … "

if [[ -n "${CAT:-}" ]]; then
  python3 suno_batch_auto.py \
    --prompts-file "$PROMPTS" \
    --only-category "$CAT" \
    --library-root "$ROOT" \
    --submit-only \
    --no-wait-enter
else
  python3 suno_batch_auto.py \
    --prompts-file "$PROMPTS" \
    --library-root "$ROOT" \
    --bulk-submit \
    --no-wait-enter
fi

echo ""
echo "✅ 生成任务结束。请用「StateVerge Radio 下载」快捷方式下载。"
