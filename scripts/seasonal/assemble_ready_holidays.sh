#!/usr/bin/env bash
# Assemble full 2h MVs for any variant that has 24 songs in the suno inbox.
#
# Usage:
#   scripts/seasonal/assemble_ready_holidays.sh           # all ready
#   scripts/seasonal/assemble_ready_holidays.sh christmas  # one holiday
set -uo pipefail

REPO="/Users/ziweizhang/StateVerge"
INBOX="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno"
RENDER="/Volumes/SV_CACHE/renders/stateverge_holiday_mvs_v1"
PUBLISHED="/Volumes/SV_CACHE/renders/stateverge_holiday_mvs_v1/published"
LOG="$REPO/data/holiday_albums/_assemble_master.log"
PY="$REPO/.venv_audio/bin/python3"

mkdir -p "$PUBLISHED" "$(dirname "$LOG")"

FILTER="${1:-}"

echo "[assemble] $(date '+%Y-%m-%d %H:%M:%S') start" | tee -a "$LOG"

while IFS=$'\t' read -r hk vk slug; do
  [[ -z "$slug" ]] && continue
  if [[ -n "$FILTER" && "$hk" != "$FILTER" ]]; then continue; fi
  n=$(find "$INBOX/$slug" -maxdepth 1 -name '*.mp3' 2>/dev/null | wc -l | tr -d ' ')
  out="$RENDER/$hk/$slug/${slug}.mp4"
  if [[ "$n" -lt 24 ]]; then
    echo "[assemble] SKIP $slug ($n/24 audio)" | tee -a "$LOG"
    continue
  fi
  if [[ -f "$out" ]]; then
    echo "[assemble] SKIP $slug (already rendered)" | tee -a "$LOG"
    continue
  fi
  echo "[assemble] $(date '+%H:%M:%S') BUILD $slug" | tee -a "$LOG"
  if "$PY" -m agents.holiday_albums.cli assemble --holiday "$hk" --variant "$vk" \
      --songs-dir "$INBOX/$slug" >>"$LOG" 2>&1; then
    thumb="$RENDER/$hk/$slug/${slug}_thumb.jpg"
    pub_dir="$PUBLISHED/$hk/$slug"
    mkdir -p "$pub_dir"
    cp -f "$out" "$pub_dir/"
    [[ -f "$thumb" ]] && cp -f "$thumb" "$pub_dir/"
    meta="$REPO/data/holiday_albums/$hk/${slug}.youtube.json"
    [[ -f "$meta" ]] && cp -f "$meta" "$pub_dir/"
    echo "[assemble] OK $slug -> $pub_dir" | tee -a "$LOG"
  else
    echo "[assemble] ERR $slug (see log)" | tee -a "$LOG"
  fi
done < <("$PY" - <<PY
import sys
sys.path.insert(0, "$REPO")
from agents.holiday_albums.spec import load_config
cfg = load_config()
for hk in cfg.holiday_keys():
    for vk in cfg.variant_keys(hk):
        v = cfg.get_variant(hk, vk)
        print(f"{hk}\t{vk}\t{v.slug}")
PY
)

echo "[assemble] $(date '+%Y-%m-%d %H:%M:%S') done" | tee -a "$LOG"
