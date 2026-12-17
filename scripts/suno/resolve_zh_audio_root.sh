#!/bin/bash
# Resolve writable Suno audio root for StateVerge Music 国语 v3 (primary → fallback).
resolve_zh_audio_root() {
  local primary="${STATEVERGE_ZH_AUDIO_ROOT:-/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/05_cinematic/v3_zh}"
  local fallback="${STATEVERGE_ZH_AUDIO_ROOT_FALLBACK:-/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno/05_cinematic/v3_zh}"
  local d
  for d in "$primary" "$fallback"; do
    if mkdir -p "$d" 2>/dev/null && touch "$d/.write_probe" 2>/dev/null; then
      rm -f "$d/.write_probe"
      printf '%s' "$d"
      return 0
    fi
  done
  echo "FATAL: no writable zh audio root (tried: $primary, $fallback)" >&2
  return 1
}
