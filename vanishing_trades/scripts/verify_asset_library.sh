#!/usr/bin/env bash
# 全库校验：检查每个索引文件能否 ffprobe；可选自动重下损坏项。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

REPAIR=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --repair) REPAIR=1; shift ;;
    *) echo "用法: $0 [--repair]" >&2; exit 1 ;;
  esac
done

if [[ -f "$ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/.env"
  set +a
fi

ARGS=(--verify-library)
if [[ "$REPAIR" -eq 1 ]]; then
  ARGS+=(--repair-library)
fi

exec "$ROOT/.venv/bin/python" main.py "${ARGS[@]}"
