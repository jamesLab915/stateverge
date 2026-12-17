#!/bin/zsh
cd "$(dirname "$0")" || exit 1
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"
echo "Envato 清单下载器 (envato_dl)"
echo ""
python3 envato_dl.py status --pack sleep_music
echo ""
read -r "?按 Enter 开始下载 sleep_music 队列… "
python3 envato_dl.py run --pack sleep_music
echo ""
read -r "?完成，按 Enter 关闭… "
