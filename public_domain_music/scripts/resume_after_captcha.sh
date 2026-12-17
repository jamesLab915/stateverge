#!/bin/bash
# Resume PD Chinese Music V1 after manual Cloudflare verify on suno.com/create
set -euo pipefail
cd "$(dirname "$0")/../.."
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"
export SUNO_UI_ONLY=1
export SUNO_HEADLESS=1
rm -f "$HOME/StateVerge/data/suno_browser_profile/SingletonLock" 2>/dev/null || true
.venv/bin/python3 scripts/suno/suno_batch_auto.py \
  --prompts-file data/public_domain_music/generations/suno_prompts_v1_minimal.json \
  --library-root /Volumes/SV_BACKUP/suno/public_domain_chinese_music_v1 \
  --no-wait-enter
.venv/bin/python3 public_domain_music/cli.py run-v1 --skip-suno
