#!/bin/bash
# Free SV_CACHE (SSD) by moving cold data to SV_BACKUP (HDD).
# Does NOT touch: ferry, mv素材, 04_AUDIO, DJI_素材库 (unique vs HDD copy).
set -euo pipefail

SSD="${SV_CACHE:-/Volumes/SV_CACHE}"
HDD="${SV_BACKUP:-/Volumes/SV_BACKUP}"
DRY="${DRY_RUN:-0}"
LOG="${HOME}/StateVerge_Control_Center/logs/storage_free_sv_cache_$(date +%Y%m%d_%H%M%S).log"
mkdir -p "$(dirname "$LOG")" "${HDD}/deliverables" "${HDD}/CACHE"

mv_safe() {
  local src="$1" dst="$2"
  if [[ ! -e "$src" ]]; then
    echo "[skip] missing $src" | tee -a "$LOG"
    return 0
  fi
  mkdir -p "$(dirname "$dst")"
  if [[ -e "$dst" ]]; then
    echo "[skip] dest exists $dst" | tee -a "$LOG"
    return 0
  fi
  echo "[move] $src -> $dst" | tee -a "$LOG"
  if [[ "$DRY" == "1" ]]; then return 0; fi
  mv "$src" "$dst"
}

rsync_then_rm() {
  local src="$1" dst="$2"
  if [[ ! -d "$src" ]]; then
    echo "[skip] missing $src" | tee -a "$LOG"
    return 0
  fi
  echo "[rsync] $src -> $dst" | tee -a "$LOG"
  if [[ "$DRY" == "1" ]]; then return 0; fi
  mkdir -p "$dst"
  rsync -a --info=progress2 "$src/" "$dst/"
  local s d
  s=$(find "$src" -type f ! -name '._*' | wc -l | tr -d ' ')
  d=$(find "$dst" -type f ! -name '._*' | wc -l | tr -d ' ')
  if [[ "$s" == "$d" ]]; then
    echo "[rm] verified $s files — removing $src" | tee -a "$LOG"
    rm -rf "$src"
  else
    echo "[abort] file count mismatch src=$s dst=$d — NOT deleting $src" | tee -a "$LOG"
    return 1
  fi
}

echo "=== free_sv_cache_ssd $(date -Iseconds) ===" | tee "$LOG"
df -h "$SSD" "$HDD" | tee -a "$LOG"

# Phase 1 — published / project cold storage (~160GB)
mv_safe "$SSD/deliverables/nyc_long_daily" "$HDD/deliverables/nyc_long_daily"
mv_safe "$SSD/nyc_hook_shorts_deliverables" "$HDD/deliverables/nyc_hook_shorts"
mv_safe "$SSD/vanishing_trades" "$HDD/vanishing_trades"
mv_safe "$SSD/long_daily_build" "$HDD/CACHE/long_daily_build"

# Phase 2 — raw driving raws (large; only if DRIVING_MIGRATE=1)
if [[ "${DRIVING_MIGRATE:-0}" == "1" ]]; then
  rsync_then_rm "$SSD/driving" "$HDD/driving"
fi

echo "=== done ===" | tee -a "$LOG"
df -h "$SSD" "$HDD" | tee -a "$LOG"
