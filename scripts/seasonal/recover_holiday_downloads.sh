#!/usr/bin/env bash
# Download songs already in Suno workspace for pending holiday variants.
set -uo pipefail

REPO="/Users/ziweizhang/StateVerge"
INBOX="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno"
PY="$REPO/.venv_suno/bin/python3"
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"
export SUNO_HEADLESS="${SUNO_HEADLESS:-0}"
export PYTHONUNBUFFERED=1

while IFS=$'\t' read -r hk slug; do
  [[ -z "$slug" ]] && continue
  n=$(find "$INBOX/$slug" -maxdepth 1 -name '*.mp3' 2>/dev/null | wc -l | tr -d ' ')
  need=$((24 - n))
  [[ "$need" -le 0 ]] && continue
  prompts="$REPO/data/holiday_albums/$hk/${hk}_suno_prompts.json"
  [[ -f "$prompts" ]] || continue
  echo "[recover] $slug $n/24 — download-only up to $need"
  "$PY" "$REPO/scripts/suno/suno_batch_auto.py" \
    --prompts-file "$prompts" \
    --library-root "$INBOX" \
    --only-category "$slug" \
    --download-only \
    --no-wait-enter || true
done < <("$REPO/.venv_audio/bin/python3" - <<PY
import sys
sys.path.insert(0, "$REPO")
from pathlib import Path
from agents.holiday_albums.spec import load_config
INBOX = Path("$INBOX")
cfg = load_config()
for hk in cfg.holiday_keys():
    for vk in cfg.variant_keys(hk):
        slug = cfg.get_variant(hk, vk).slug
        n = len(list((INBOX / slug).glob("*.mp3"))) if (INBOX / slug).is_dir() else 0
        if n < 24:
            print(f"{hk}\t{slug}")
PY
)
