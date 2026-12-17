#!/usr/bin/env bash
# 最高画质本地出片：Real-ESRGAN 4x + CosyVoice mysef + 8Mbps 编码
# 默认选题 switchboard_operator（电话接线员，素材已就绪）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

TRADE="${1:-switchboard_operator}"
LANG="${2:-zh}"

if [[ -f "$ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/.env"
  set +a
fi

if [[ -f "$ROOT/config/cosyvoice_voices.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/config/cosyvoice_voices.env"
  set +a
fi

if [[ -z "${OPENAI_API_KEY:-}" ]]; then
  echo "错误: 请设置 OPENAI_API_KEY" >&2
  exit 1
fi

REALESRGAN_BIN="${REALESRGAN_BIN:-/Volumes/SV_CACHE/tools/realesrgan-ncnn-vulkan/realesrgan-ncnn-vulkan}"
if [[ ! -x "$REALESRGAN_BIN" ]]; then
  echo "错误: 找不到 Real-ESRGAN: $REALESRGAN_BIN" >&2
  exit 1
fi

export REALESRGAN_BIN
export REALESRGAN_SCALE="${REALESRGAN_SCALE:-4}"
export REALESRGAN_MODEL="${REALESRGAN_MODEL:-realesrgan-x4plus}"
export UPSCALE_MAX_CLIPS="${UPSCALE_MAX_CLIPS:-2}"
# 留空 = CRF 18 质量优先；设具体值如 "12M" 可改为固定码率
export VIDEO_BITRATE="${VIDEO_BITRATE:-}"

LOG="$ROOT/logs/hq_4x_${TRADE}_$(date +%Y%m%d_%H%M%S).log"
mkdir -p "$ROOT/logs"

echo "选题: $TRADE | 4x=$REALESRGAN_SCALE | 模型=$REALESRGAN_MODEL | 超分条数=$UPSCALE_MAX_CLIPS"
echo "日志: $LOG"

exec "$ROOT/.venv/bin/python" main.py \
  --trade "$TRADE" \
  --lang "$LANG" \
  --tts-engine cosyvoice \
  --force \
  --skip-upload \
  --no-require-review \
  --skip-quality-gate \
  --generate-thumbnail \
  --bundle-deliverable \
  "${@:3}" 2>&1 | tee "$LOG"
