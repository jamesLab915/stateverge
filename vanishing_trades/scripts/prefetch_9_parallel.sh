#!/usr/bin/env bash
# 并行预处理后 9 集：step1(下载) + step3(脚本) + step4(TTS)，跳过超分
# 跑完后第 1 集超分结束即可直接合成，整体节省 6-8 小时
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

TRADES=(
  iceman
  chimney_sweep
  newsboy
  lamplighter
  organ_grinder
  pinsetter
  telegram_messenger
  elevator_operator
  blacksmith
)

# 同时并发数：step1/3/4 主要用 CPU + 网络，3 并发不压 GPU
MAX_JOBS=3

if [[ -f "$ROOT/.env" ]]; then
  set -a; source "$ROOT/.env"; set +a
fi
if [[ -f "$ROOT/config/cosyvoice_voices.env" ]]; then
  set -a; source "$ROOT/config/cosyvoice_voices.env"; set +a
fi

if [[ -z "${OPENAI_API_KEY:-}" ]]; then
  echo "错误: 请设置 OPENAI_API_KEY" >&2; exit 1
fi

LOGDIR="$ROOT/logs/prefetch_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$LOGDIR"
echo "预处理日志目录: $LOGDIR"
echo "并发数: $MAX_JOBS | 选题: ${#TRADES[@]} 集"
echo "======================================="

run_one() {
  local TRADE="$1"
  local LOG="$LOGDIR/${TRADE}.log"
  echo "[$(date +%H:%M)] 开始预处理: $TRADE" | tee -a "$LOG"
  "$ROOT/.venv/bin/python" main.py \
    --trade "$TRADE" \
    --lang zh \
    --tts-engine cosyvoice \
    --skip-upscale \
    --skip-upload \
    --no-require-review \
    --skip-quality-gate \
    --force \
    >> "$LOG" 2>&1
  local EXIT=$?
  if [[ $EXIT -eq 0 ]]; then
    echo "[$(date +%H:%M)] ✓ $TRADE 预处理完成" | tee -a "$LOG"
  else
    echo "[$(date +%H:%M)] ✗ $TRADE 预处理失败 (exit=$EXIT)" | tee -a "$LOG"
  fi
  return $EXIT
}

export -f run_one
export ROOT OPENAI_API_KEY COSYVOICE_SPEAKER COSYVOICE_VOICE_MYSEF COSYVOICE_VOICE_2323

PASS=0; FAIL=0
ACTIVE_PIDS=()

for TRADE in "${TRADES[@]}"; do
  # 控制并发数
  while [[ ${#ACTIVE_PIDS[@]} -ge $MAX_JOBS ]]; do
    NEW_PIDS=()
    for PID in "${ACTIVE_PIDS[@]}"; do
      if kill -0 "$PID" 2>/dev/null; then
        NEW_PIDS+=("$PID")
      else
        wait "$PID" && PASS=$((PASS+1)) || FAIL=$((FAIL+1))
      fi
    done
    ACTIVE_PIDS=("${NEW_PIDS[@]}")
    [[ ${#ACTIVE_PIDS[@]} -ge $MAX_JOBS ]] && sleep 10
  done

  run_one "$TRADE" &
  NEW_PID=$!
  ACTIVE_PIDS+=($NEW_PID)
  echo "[$(date +%H:%M)] 已启动 $TRADE (PID: $NEW_PID，当前并发: ${#ACTIVE_PIDS[@]})"
done

# 等待所有剩余任务
for PID in "${ACTIVE_PIDS[@]}"; do
  wait "$PID" && PASS=$((PASS+1)) || FAIL=$((FAIL+1))
done

echo ""
echo "======================================="
echo "预处理完成: $(date)"
echo "成功: $PASS  失败: $FAIL"
echo "日志: $LOGDIR"
echo "======================================="
osascript -e "display notification \"预处理完成 成功:$PASS 失败:$FAIL\" with title \"消失的职业 预处理\" sound name \"Blow\""
