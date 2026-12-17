#!/usr/bin/env bash
# Download all holiday variants from Suno workspace, then organize + deduplicate.
#
# Usage:
#   scripts/suno/download_all_holiday.sh [--probe]
#
# Generation order in Suno workspace (newest = card 0):
#   winter_a              6 songs   skip=0
#   independence_day_a   12 songs   skip=6
#   autumn_a             46 songs   skip=18
#   summer_c            144 songs   skip=64
#   summer_b            144 songs   skip=208
#   summer_a            144 songs   skip=352
#   valentines_c        144 songs   skip=496
#   valentines_b        144 songs   skip=640
#   valentines_a        144 songs   skip=784
#   new_year_c          144 songs   skip=928
#   new_year_b          144 songs   skip=1072
#   new_year_a          144 songs   skip=1216
#   thanksgiving_c      144 songs   skip=1360
#   thanksgiving_b      144 songs   skip=1504
#   thanksgiving_a      144 songs   skip=1648
#   halloween_a          34 songs   skip=1792
#   christmas_c          24 songs   skip=1826
#   (christmas_a + b already downloaded — 24 each)
#   easter_a             56 songs   skip=1850

set -euo pipefail

REPO="/Users/ziweizhang/StateVerge"
PY="$REPO/.venv_suno/bin/python3"
DL="$REPO/scripts/suno/suno_download_pending.py"
INBOX="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno"
ORGANIZE="$REPO/scripts/suno/organize_holiday_downloads.py"

if [[ "${1:-}" == "--probe" ]]; then
  echo "=== Probing Suno workspace ==="
  rm -f "$REPO/data/suno_browser_profile/Singleton"*
  "$PY" "$DL" --probe --no-prompt --library-root "$INBOX"
  exit 0
fi

echo "=== Starting holiday bulk download ==="
echo "Target: take newest 24 songs per variant from Suno workspace"
echo "Already downloaded: christmas/orchestral (24), christmas/gospel_pop (24)"
echo ""

rm -f "$REPO/data/suno_browser_profile/Singleton"*

# Build --plan string: category:count:skip
# For variants with <24 generated, take all available.
# For variants with >=24, take newest 24 (skip to their offset).
PLAN="winter_a_orchestral_snowscape:6:0,\
independence_day_a_patriotic_orchestral:12:6,\
autumn_a_cinematic_piano_strings:24:18,\
summer_c_worship_outdoor:24:64,\
summer_b_chillwave_lo_fi:24:208,\
summer_a_tropical_pop:24:352,\
valentines_c_rb_soul:24:496,\
valentines_b_contemporary_pop_ballad:24:640,\
valentines_a_late_night_jazz:24:784,\
new_year_c_electronic_atmospheric:24:928,\
new_year_b_reflective_acoustic:24:1072,\
new_year_a_epic_cinematic:24:1216,\
thanksgiving_c_meditative_piano:24:1360,\
thanksgiving_b_soul_gospel:24:1504,\
thanksgiving_a_americana_folk:24:1648,\
halloween_a_cinematic_horror_orchestral:24:1792,\
christmas_c_solo_piano_ambient:24:1826,\
easter_a_sacred_choral:24:1850"

echo "Plan: 18 variants, ~390 songs to download"
echo "Estimated time: 90-120 minutes"
echo ""

"$PY" "$DL" \
  --plan "$PLAN" \
  --library-root "$INBOX" \
  --no-prompt

echo ""
echo "=== Download complete — running organize + dedup ==="
"$PY" "$ORGANIZE"
