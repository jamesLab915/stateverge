#!/usr/bin/env bash
# 本机 Topaz 批量超分（读 asset_library.csv → processed/topaz/）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -f "$ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/.env"
  set +a
fi

ENV_FILE="${TOPAZ_BATCH_ENV:-$ROOT/config/topaz_batch.env}"
if [[ ! -f "$ENV_FILE" && -f "$ROOT/config/topaz_batch.env.example" ]]; then
  echo "提示: 复制 config/topaz_batch.env.example → config/topaz_batch.env 并填入 GUI 导出参数" >&2
fi

exec "$ROOT/.venv/bin/python" "$ROOT/scripts/batch_topaz_local.py" --env-file "$ENV_FILE" "$@"
