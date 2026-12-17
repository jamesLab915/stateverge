#!/usr/bin/zsh
# Download sleep + spa from Suno /create → My Workspace (newest cards first).
#
# Workspace order (newest at card 0):
#   If you generated SLEEP first, then SPA → top 50 cards are SPA, not sleep.
#   Use:  spa (count 50)  then  sleep (--skip 50)
#
#   If you generated SPA first, then SLEEP → top 50 are sleep (your commands below).
#
set -euo pipefail
cd "$(dirname "$0")"

LIB="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno"
PY=python3

# --- 方案 A：先生成 sleep，再生成 spa（spa 在最上面）---
download_spa_then_sleep() {
  echo "=== 1/2 spa（最新 50 张卡）==="
  "$PY" suno_download_pending.py --category spa --count 50 --library-root "$LIB"
  echo "=== 2/2 sleep（跳过最新 50 张 = spa）==="
  "$PY" suno_download_pending.py --category sleep --count 50 --skip 50 --library-root "$LIB"
}

# --- 方案 B：先生成 spa，再生成 sleep（sleep 在最上面）---
download_sleep_then_spa() {
  echo "=== 1/2 sleep（最新 50 张卡）==="
  "$PY" suno_download_pending.py --category sleep --count 50 --library-root "$LIB"
  echo "=== 2/2 spa（跳过最新 50 张 = sleep）==="
  "$PY" suno_download_pending.py --category spa --count 50 --skip 50 --library-root "$LIB"
}

case "${1:-sleep-first}" in
  sleep-first|B|b)
    download_sleep_then_spa
    ;;
  spa-first|A|a)
    download_spa_then_sleep
    ;;
  *)
    echo "用法: $0 [sleep-first|spa-first]"
    echo "  sleep-first  先下 sleep 再 spa --skip 50（要求 sleep 在 Workspace 最上面）"
    echo "  spa-first    先下 spa 再 sleep --skip 50（要求 spa 在最上面，batch 默认顺序）"
    exit 1
    ;;
esac

echo ""
echo "完成。目录："
echo "  $LIB/sleep"
echo "  $LIB/spa"
