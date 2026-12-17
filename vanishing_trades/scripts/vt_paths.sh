#!/usr/bin/env bash
# 打印 VanishingTrades 数据路径（外置卷）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
"$ROOT/.venv/bin/python" -c "
from config import settings
print('DATA_DIR=' + str(settings.data_dir))
print('ASSET_LIBRARY=' + str(settings.asset_library_dir))
"
