#!/usr/bin/env bash
# 单次补库检查（供 launchd 每 3 分钟调用，或手动执行）。
# 未达目标且没有正在跑的 build-library → 跑一轮下载。
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

TARGET="${1:-300}"
PER_QUERY="${2:-12}"
MAX_ROUND="${3:-20}"
LOG="${ROOT}/logs/ensure_library_fill.log"
LABEL="com.stateverge.vanishing-trades.library-fill"

VT_LIBRARY="$("$ROOT/.venv/bin/python" -c 'from config import settings; print(settings.asset_library_dir)' 2>/dev/null)" || VT_LIBRARY="/Volumes/SV_CACHE/vanishing_trades/data/asset_library"
LOCKDIR="${VT_LIBRARY}/.build.lockdir"

mkdir -p "${ROOT}/logs" "${VT_LIBRARY}"

log() { echo "[ensure-fill] $(date '+%Y-%m-%d %H:%M:%S') $*" | tee -a "$LOG"; }

if [[ -f "$ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/.env"
  set +a
fi

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:${PATH:-}"

total="$("$ROOT/.venv/bin/python" -c "from pipeline.asset_library import stats; print(stats()['total'])" 2>/dev/null || echo 0)"
log "检查：${total}/${TARGET}"

if [[ "${total}" -ge "${TARGET}" ]]; then
  log "已达目标 ${total}>=${TARGET}，开始全库校验（含自动修复）…"
  set +e
  "$ROOT/.venv/bin/python" main.py --verify-library --repair-library 2>&1 | tee -a "$LOG"
  verify_rc=${PIPESTATUS[0]}
  set -e
  log "校验完成 exit=$verify_rc"
  "$ROOT/.venv/bin/python" main.py --library-stats 2>&1 | tee -a "$LOG"
  log "停止 launchd 定时任务"
  launchctl bootout "gui/$(id -u)/${LABEL}" 2>/dev/null || true
  exit "$verify_rc"
fi

if pgrep -f "main.py --build-library" >/dev/null 2>&1; then
  log "build-library 已在运行，跳过"
  exit 0
fi

# 清理陈旧文件锁
if [[ -d "$LOCKDIR" ]]; then
  if [[ -f "$LOCKDIR/pid" ]]; then
    lp="$(cat "$LOCKDIR/pid" 2>/dev/null || true)"
    if [[ -n "$lp" ]] && kill -0 "$lp" 2>/dev/null; then
      log "另一实例持锁 (pid $lp)，跳过"
      exit 0
    fi
  fi
  rm -rf "$LOCKDIR"
fi

log "开始一轮 build-library（per_query=${PER_QUERY} max_round=${MAX_ROUND}）"
set +e
"$ROOT/.venv/bin/python" main.py \
  --build-library \
  --library-target "$TARGET" \
  --library-per-query "$PER_QUERY" \
  --library-max-per-round "$MAX_ROUND" \
  2>&1 | tee -a "$LOG"
rc=${PIPESTATUS[0]}
set -e

new_total="$("$ROOT/.venv/bin/python" -c "from pipeline.asset_library import stats; print(stats()['total'])")"
log "本轮结束 exit=$rc，合计 ${new_total}/${TARGET}"
exit "$rc"
