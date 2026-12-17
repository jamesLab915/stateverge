#!/usr/bin/env bash
# 持续下载直到素材库达到目标条数（默认 300）。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

TARGET="${1:-300}"
PER_QUERY="${2:-12}"
VT_DATA="$("$ROOT/.venv/bin/python" -c 'from config import settings; print(settings.data_dir)')"
VT_LIBRARY="$("$ROOT/.venv/bin/python" -c 'from config import settings; print(settings.asset_library_dir)')"
LOCKDIR="${VT_LIBRARY}/.build.lockdir"
LOG="${ROOT}/logs/fill_library_to_${TARGET}.log"
PIDFILE="${ROOT}/logs/fill_library.pid"

mkdir -p "${VT_LIBRARY}" "${ROOT}/logs"

log() { echo "[fill-library] $*" | tee -a "$LOG"; }

if [[ -f "$PIDFILE" ]]; then
  old_pid="$(cat "$PIDFILE")"
  if kill -0 "$old_pid" 2>/dev/null; then
    log "已在运行 (pid $old_pid)，退出"
    exit 0
  fi
fi
echo $$ >"$PIDFILE"

cleanup() {
  rm -f "$PIDFILE"
  rm -rf "$LOCKDIR"
}
trap cleanup EXIT INT TERM

acquire_lock() {
  while ! mkdir "$LOCKDIR" 2>/dev/null; do
    if [[ -f "$LOCKDIR/pid" ]]; then
      lp="$(cat "$LOCKDIR/pid" 2>/dev/null || echo "")"
      if [[ -n "$lp" ]] && ! kill -0 "$lp" 2>/dev/null; then
        log "清理陈旧锁 (pid $lp 已退出)"
        rm -rf "$LOCKDIR"
        continue
      fi
    fi
    log "另一 build-library 正在运行，60s 后重试…"
    sleep 60
  done
  echo $$ >"$LOCKDIR/pid"
}

release_lock() {
  rm -rf "$LOCKDIR"
}

log "目标: ${TARGET} 条 (per_query=${PER_QUERY})"

while true; do
  acquire_lock

  TOTAL="$("$ROOT/.venv/bin/python" -c "
from pipeline.asset_library import stats
print(stats()['total'])
")"
  log "当前: ${TOTAL} / ${TARGET}"

  if [[ "$TOTAL" -ge "$TARGET" ]]; then
    log "已达目标"
    release_lock
    break
  fi

  set +e
  "$ROOT/.venv/bin/python" main.py \
    --build-library \
    --library-target "$TARGET" \
    --library-per-query "$PER_QUERY" \
    2>&1 | tee -a "$LOG"
  rc=${PIPESTATUS[0]}
  set -e
  if [[ "$rc" -ne 0 ]]; then
    log "本轮 build 异常 (exit $rc)，60s 后重试…"
  fi

  release_lock
  sleep 15
done

"$ROOT/.venv/bin/python" main.py --library-stats | tee -a "$LOG"
