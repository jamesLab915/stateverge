#!/usr/bin/env bash
# Holiday Suno generation via studio-api-prod (Playwright logged-in profile).
#
# Prerequisites:
#   scripts/suno/suno_reauth.py   # login once
#   .venv_suno/bin/pip install -r suno_pipeline/requirements.txt
#   playwright install chromium
#
# Usage:
#   scripts/seasonal/run_holiday_suno_api.sh              # all pending in queue
#   scripts/seasonal/run_holiday_suno_api.sh --limit 5      # smoke test
#   scripts/seasonal/run_holiday_suno_api.sh --credits
set -euo pipefail

REPO="/Users/ziweizhang/StateVerge"
INBOX="/Volumes/SV_CACHE/04_AUDIO/music/stateverge_suno"
CSV="$REPO/data/holiday_albums/_suno_queue.csv"
VENV="$REPO/.venv_suno/bin/python3"
LOG="$REPO/data/holiday_albums/_suno_api.log"

export PYTHONUNBUFFERED=1
export SUNO_HEADLESS=1

"$VENV" -m pip install -q -r "$REPO/suno_pipeline/requirements.txt" 2>/dev/null || true

if [[ "${1:-}" == "--credits" ]]; then
  exec "$VENV" "$REPO/suno_pipeline/generate.py" --credits
fi

LIMIT=0
if [[ "${1:-}" == "--limit" && -n "${2:-}" ]]; then
  LIMIT="$2"
fi
LIMIT="${SUNO_BATCH_LIMIT:-$LIMIT}"

# Preserve API progress (suno_id/file_path); do not --refresh-counts each batch.
echo "[api] $(date '+%Y-%m-%d %H:%M:%S') sync queue CSV" | tee -a "$LOG"
"$REPO/.venv_audio/bin/python3" "$REPO/scripts/seasonal/export_holiday_suno_csv.py" --out "$CSV" | tee -a "$LOG"
"$VENV" - <<'PY' "$CSV" 2>&1 | tee -a "$LOG"
import csv, sys
from pathlib import Path
p = Path(sys.argv[1])
rows = list(csv.DictReader(p.open()))
changed = False
for r in rows:
    if r.get("status") == "running":
        r["status"] = "pending"
        changed = True
if changed:
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    print("[api] reset stale running -> pending")
PY

ARGS=(--batch "$CSV" --output-dir "$INBOX")
[[ "$LIMIT" -gt 0 ]] && ARGS+=(--batch-limit "$LIMIT")

echo "[api] $(date '+%H:%M:%S') start batch limit=${LIMIT:-all}" | tee -a "$LOG"
exec "$VENV" "$REPO/suno_pipeline/generate.py" "${ARGS[@]}" 2>&1 | tee -a "$LOG"
