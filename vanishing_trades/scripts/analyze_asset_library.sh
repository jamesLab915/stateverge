#!/usr/bin/env bash
# 批量分析素材库视频：Whisper 转录 + GPT 分类（可续跑）
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

VT_DATA="$("$ROOT/.venv/bin/python" -c 'from config import settings; print(settings.data_dir)')"
VT_LIBRARY="$("$ROOT/.venv/bin/python" -c 'from config import settings; print(settings.asset_library_dir)')"

if [[ -f "$ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/.env"
  set +a
fi

VIDEOS="${VT_LIBRARY}/videos"
OUT_CSV="${VT_LIBRARY}/video_analysis.csv"
OUT_JSON="${VT_LIBRARY}/video_analysis.json"
WHISPER_MODEL="${WHISPER_MODEL:-medium}"

exec "$ROOT/.venv/bin/python" "$ROOT/scripts/video_analyzer.py" \
  --input "$VIDEOS" \
  --output "$OUT_CSV" \
  --json "$OUT_JSON" \
  --whisper-model "$WHISPER_MODEL" \
  "$@"
