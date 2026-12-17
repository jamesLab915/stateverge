#!/usr/bin/env bash
# 本地成品：不上传 YouTube，跳过超分，生成缩略图并打包 deliverables。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

TRADE="${1:?用法: run_episode_local.sh <trade> [lang]}"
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
  echo "错误: 请设置 OPENAI_API_KEY（或写入 .env）" >&2
  exit 1
fi

exec "$ROOT/.venv/bin/python" main.py \
  --trade "$TRADE" \
  --lang "$LANG" \
  --skip-upscale \
  --skip-upload \
  --no-require-review \
  --skip-quality-gate \
  --generate-thumbnail \
  --bundle-deliverable \
  "${@:3}"
