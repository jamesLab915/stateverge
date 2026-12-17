#!/usr/bin/env bash
# 初始化素材库：导入已有下载 + 按 config 从 IA 拉公域片。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

LIMIT="${1:-100}"

exec "$ROOT/.venv/bin/python" main.py \
  --import-raw-to-library \
  --build-library \
  --library-limit "$LIMIT" \
  "${@:2}"
