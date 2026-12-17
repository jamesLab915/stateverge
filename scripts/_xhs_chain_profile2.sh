#!/bin/bash
# Wait for batch1 (78-note profile) to finish, then collect+download profile 2
# (声息所｜Sound Rest) on the freed-up session. Resumable: skip-existing handles
# any re-runs. Logs everything to a dated file under the deliverables folder.
set -u
export PLAYWRIGHT_BROWSERS_PATH="$HOME/Library/Caches/ms-playwright"
cd /Users/ziweizhang/StateVerge

OUT2="/Volumes/SV_CACHE/deliverables/xhs_sound_rest"
PROFILE2="https://xhslink.com/m/3QKkX2swqy0"
LOG2="$OUT2/_run.log"
mkdir -p "$OUT2"

echo "[chain] waiting for batch1 (78-note) process to finish..." | tee -a "$LOG2"
# Wait until the batch1 downloader process is gone (don't grep log markers — the
# terminal file header echoes the command, which contains the marker string).
sleep 20  # let the batch1 process be clearly up first
while pgrep -f "xhs_grab.py --urls-file" >/dev/null 2>&1; do
  sleep 30
done
echo "[chain] batch1 process gone at $(date)" | tee -a "$LOG2"

# Let the session settle before hitting XHS again.
sleep 60

echo "[chain] starting profile2 collect+download -> $OUT2" | tee -a "$LOG2"
.venv/bin/python scripts/xhs_grab_user.py "$PROFILE2" \
  --out "$OUT2" --pause-sec 6 2>&1 | tee -a "$LOG2"
echo "[chain] CHAIN2DONE rc=$? at $(date)" | tee -a "$LOG2"
