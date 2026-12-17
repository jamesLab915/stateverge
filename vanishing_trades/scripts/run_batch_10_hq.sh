#!/usr/bin/env bash
# 批量最高画质出片：10 个选题，顺序执行，日志独立记录
# 用法: bash scripts/run_batch_10_hq.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

TRADES=(
  switchboard_operator   # 电话接线员  ★素材已就绪
  iceman                 # 送冰工      ★素材已就绪
  chimney_sweep          # 扫烟囱工
  newsboy                # 报童
  lamplighter            # 点灯人
  organ_grinder          # 手风琴街头艺人
  pinsetter              # 保龄球摆瓶工
  telegram_messenger     # 电报员
  elevator_operator      # 电梯操作员
  blacksmith             # 铁匠
)

BATCH_LOG="$ROOT/logs/batch_10_hq_$(date +%Y%m%d_%H%M%S).log"
mkdir -p "$ROOT/logs"

echo "=======================================" | tee -a "$BATCH_LOG"
echo "批量任务启动: $(date)" | tee -a "$BATCH_LOG"
echo "共 ${#TRADES[@]} 个选题" | tee -a "$BATCH_LOG"
echo "=======================================" | tee -a "$BATCH_LOG"

PASS=0
FAIL=0
FAILED_LIST=()

for TRADE in "${TRADES[@]}"; do
  # 去掉注释部分（# 后内容）
  TRADE_KEY="${TRADE%%#*}"
  TRADE_KEY="${TRADE_KEY// /}"

  echo "" | tee -a "$BATCH_LOG"
  echo "------- [$((PASS+FAIL+1))/${#TRADES[@]}] $TRADE_KEY 开始: $(date) -------" | tee -a "$BATCH_LOG"

  EP_LOG="$ROOT/logs/hq_4x_${TRADE_KEY}_$(date +%Y%m%d_%H%M%S).log"

  if bash "$ROOT/scripts/run_episode_hq_4x.sh" "$TRADE_KEY" zh 2>&1 | tee -a "$EP_LOG" "$BATCH_LOG"; then
    echo "✓ $TRADE_KEY 完成: $(date)" | tee -a "$BATCH_LOG"
    PASS=$((PASS+1))
  else
    echo "✗ $TRADE_KEY 失败: $(date)" | tee -a "$BATCH_LOG"
    FAIL=$((FAIL+1))
    FAILED_LIST+=("$TRADE_KEY")
  fi
done

echo "" | tee -a "$BATCH_LOG"
echo "=======================================" | tee -a "$BATCH_LOG"
echo "批量完成: $(date)" | tee -a "$BATCH_LOG"
echo "成功: $PASS  失败: $FAIL" | tee -a "$BATCH_LOG"
if [[ ${#FAILED_LIST[@]} -gt 0 ]]; then
  echo "失败列表: ${FAILED_LIST[*]}" | tee -a "$BATCH_LOG"
fi
echo "=======================================" | tee -a "$BATCH_LOG"
