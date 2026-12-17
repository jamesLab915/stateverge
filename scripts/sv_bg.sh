#!/usr/bin/env bash
# sv_bg.sh —— 把任意命令丢进独立的 tmux 会话后台跑，远程断线 / 关 Cursor 都不会停。
#
# 用法：
#   scripts/sv_bg.sh <名字> <命令...>     # 启动一个后台任务（日志写到 logs/<名字>.log）
#   scripts/sv_bg.sh --list               # 看所有在跑的后台任务
#   scripts/sv_bg.sh --attach <名字>      # 进入实时画面查看（Ctrl-b 再按 d 退出但不杀任务）
#   scripts/sv_bg.sh --log <名字>         # 跟随查看日志（Ctrl-c 退出，任务继续跑）
#   scripts/sv_bg.sh --stop <名字>        # 结束某个后台任务
#
# 例子：
#   scripts/sv_bg.sh pdgen ./scripts/suno/generate_public_domain_classic_all.sh
#   scripts/sv_bg.sh sync  .venv/bin/python src/sync_paper_orders.py

set -euo pipefail

REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
LOG_DIR="$REPO_DIR/logs"
TMUX_BIN="$(command -v tmux || echo /opt/homebrew/bin/tmux)"

mkdir -p "$LOG_DIR"

usage() { sed -n '2,20p' "$0"; }

case "${1:-}" in
  ""|-h|--help)
    usage; exit 0 ;;
  --list)
    "$TMUX_BIN" ls 2>/dev/null || echo "（当前没有后台任务）"; exit 0 ;;
  --attach)
    [ -n "${2:-}" ] || { echo "用法: $0 --attach <名字>"; exit 1; }
    exec "$TMUX_BIN" attach -t "$2" ;;
  --log)
    [ -n "${2:-}" ] || { echo "用法: $0 --log <名字>"; exit 1; }
    exec tail -f "$LOG_DIR/$2.log" ;;
  --stop)
    [ -n "${2:-}" ] || { echo "用法: $0 --stop <名字>"; exit 1; }
    "$TMUX_BIN" kill-session -t "$2" && echo "已结束: $2"; exit 0 ;;
esac

NAME="$1"; shift
[ "$#" -ge 1 ] || { echo "缺少要运行的命令。用法: $0 <名字> <命令...>"; exit 1; }

if "$TMUX_BIN" has-session -t "$NAME" 2>/dev/null; then
  echo "已存在同名任务 '$NAME'。先 --stop $NAME 再启动，或换个名字。"; exit 1
fi

LOG_FILE="$LOG_DIR/$NAME.log"
TS="$(date '+%Y-%m-%d %H:%M:%S')"

# 在独立 tmux 会话里运行；命令输出同时写进日志，会话结束后保留窗口以便看报错。
CMD="$*"
"$TMUX_BIN" new-session -d -s "$NAME" -c "$REPO_DIR" \
  "echo '[sv_bg] $TS 启动: $CMD'; { $CMD; } 2>&1 | tee -a '$LOG_FILE'; echo '[sv_bg] 任务结束，按回车关闭'; read"

echo "✅ 已在后台启动: $NAME"
echo "   命令: $CMD"
echo "   日志: $LOG_FILE"
echo "   实时查看: scripts/sv_bg.sh --log $NAME"
echo "   进入画面: scripts/sv_bg.sh --attach $NAME"
