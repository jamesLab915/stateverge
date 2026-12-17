#!/usr/bin/env bash
# 监控素材库补库：每隔几分钟检查，进程死掉且未达目标则自动重启。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

TARGET="${1:-300}"
PER_QUERY="${2:-12}"
INTERVAL="${3:-180}"   # 秒，默认 3 分钟
MAX_ROUND="${4:-20}"
LOG="${ROOT}/logs/watch_fill_library.log"
PIDFILE="${ROOT}/logs/watch_fill_library.pid"
FILL_PIDFILE="${ROOT}/logs/fill_library.pid"

VT_LIBRARY="$("$ROOT/.venv/bin/python" -c 'from config import settings; print(settings.asset_library_dir)')"

mkdir -p "${ROOT}/logs"

log() { echo "[watch-fill] $(date '+%Y-%m-%d %H:%M:%S') $*" >> "$LOG"; }

if [[ -f "$PIDFILE" ]]; then
  old="$(cat "$PIDFILE")"
  if kill -0 "$old" 2>/dev/null; then
    log "watchdog 已在运行 (pid $old)"
    exit 0
  fi
fi
echo $$ >"$PIDFILE"
trap 'rm -f "$PIDFILE"' EXIT INT TERM

log "启动监控：目标 ${TARGET} 条，间隔 ${INTERVAL}s，per_query=${PER_QUERY} max_round=${MAX_ROUND}"

is_fill_running() {
  if [[ -f "$FILL_PIDFILE" ]]; then
    fp="$(cat "$FILL_PIDFILE")"
    kill -0 "$fp" 2>/dev/null && return 0
  fi
  pgrep -f "fill_library_to.sh ${TARGET}" >/dev/null 2>&1 && return 0
  pgrep -f "main.py --build-library --library-target ${TARGET}" >/dev/null 2>&1 && return 0
  return 1
}

get_total() {
  "$ROOT/.venv/bin/python" -c "from pipeline.asset_library import stats; print(stats()['total'])"
}

restart_fill() {
  rm -f "$FILL_PIDFILE"
  rm -rf "${VT_LIBRARY}/.build.lockdir"
  log "重启 fill_library_to.sh …"
  nohup bash "$ROOT/scripts/fill_library_to.sh" "$TARGET" "$PER_QUERY" "$MAX_ROUND" >>"$LOG" 2>&1 &
  disown -h 2>/dev/null || true
  sleep 5
}

while true; do
  total="$(get_total)"
  running=false
  if is_fill_running; then
    running=true
  fi

  log "检查：${total}/${TARGET} 条，补库进程=${running}"

  if [[ "$total" -ge "$TARGET" ]]; then
    log "已达目标 ${total} >= ${TARGET}，监控结束"
    "$ROOT/.venv/bin/python" main.py --library-stats 2>&1 | tee -a "$LOG"
    exit 0
  fi

  if ! "$running"; then
    log "补库未运行且未达目标，触发重启"
    restart_fill
  fi

  sleep "$INTERVAL"
done
