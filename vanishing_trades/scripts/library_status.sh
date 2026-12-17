#!/usr/bin/env bash
# 查看素材库补库 / 分析任务是否在跑
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

VT_LIBRARY="$("$ROOT/.venv/bin/python" -c 'from config import settings; print(settings.asset_library_dir)')"

echo "=== 数据路径 ==="
bash "$ROOT/scripts/vt_paths.sh"
echo ""

echo "=== 进程 ==="
pgrep -fl 'watch_fill_library|fill_library_to|build-library|video_analyzer' || echo "(无相关进程)"

if [[ -f "$ROOT/logs/fill_library.pid" ]]; then
  pid="$(cat "$ROOT/logs/fill_library.pid")"
  if kill -0 "$pid" 2>/dev/null; then
    echo "fill_library pid: $pid (running)"
  else
    echo "fill_library pid: $pid (stale)"
  fi
fi
if [[ -f "$ROOT/logs/watch_fill_library.pid" ]]; then
  pid="$(cat "$ROOT/logs/watch_fill_library.pid")"
  if kill -0 "$pid" 2>/dev/null; then
    echo "watchdog pid: $pid (running, 每3分钟检查)"
  else
    echo "watchdog pid: $pid (stale)"
  fi
fi

echo ""
echo "=== 素材库 ==="
"$ROOT/.venv/bin/python" main.py --library-stats

if [[ -f "$VT_LIBRARY/video_analysis.csv" ]]; then
  lines="$(wc -l <"$VT_LIBRARY/video_analysis.csv" | tr -d ' ')"
  echo ""
  echo "=== 视频分析 CSV 行数（含表头）: $lines ==="
fi

REPORT="$VT_LIBRARY/verification_report.json"
if [[ -f "$REPORT" ]]; then
  echo ""
  echo "=== 上次校验报告 ==="
  "$ROOT/.venv/bin/python" -c "
import json
from pathlib import Path
r=json.loads(Path('$REPORT').read_text())
print(f'  ok: {r.get(\"ok\")} / {r.get(\"total_indexed\")}  passed={r.get(\"passed\")}')
print(f'  issues: {len(r.get(\"issues\",[]))}  orphans: {len(r.get(\"orphan_files\",[]))}')
"
fi

echo ""
echo "=== LaunchAgent（推荐，系统级定时）==="
if launchctl print "gui/$(id -u)/com.stateverge.vanishing-trades.library-fill" &>/dev/null; then
  echo "library-fill launchd: 已安装"
  tail -3 "$ROOT/logs/ensure_library_fill.log" 2>/dev/null || true
else
  echo "library-fill launchd: 未安装 → bash scripts/install_library_fill_launchd.sh"
fi
echo ""
tail -5 "$ROOT/logs/fill_library_to_300.log" 2>/dev/null || echo "(无 fill 日志)"
