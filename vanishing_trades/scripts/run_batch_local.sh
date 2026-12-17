#!/usr/bin/env bash
# 批量本地成品：读 CSV，默认 skip_upload + 缩略图 + deliverables。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

CSV="${1:-data/queue/top20.csv}"
LIMIT="${2:-}"

if [[ -f "$ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/.env"
  set +a
fi

if [[ -z "${OPENAI_API_KEY:-}" ]]; then
  echo "错误: 请设置 OPENAI_API_KEY（或写入 .env）" >&2
  exit 1
fi

ARGS=(--batch "$CSV" --batch-only-pending --skip-upscale --skip-upload --no-require-review --bundle-deliverable)
if [[ -n "$LIMIT" ]]; then
  ARGS+=(--batch-limit "$LIMIT")
fi

exec "$ROOT/.venv/bin/python" main.py "${ARGS[@]}"
