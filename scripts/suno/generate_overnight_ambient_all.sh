#!/bin/bash
# Generate all 10 Overnight Ambient volumes (100 songs total)
set -euo pipefail
cd "$(dirname "$0")"

python3 build_overnight_ambient_catalog.py >/dev/null

for vol in $(seq -w 1 10); do
  echo "========== sv_overnight_ambient_vol${vol} =========="
  ./generate_overnight_ambient_album.sh "sv_overnight_ambient_vol${vol}"
done

echo "Done: 100-song Overnight Ambient library generation queued/completed per volume."
