#!/bin/bash
# Initialize StateVerge v2 batch: fresh folder + 100-song differentiated catalog.
set -euo pipefail
cd "$(dirname "$0")"

ROOT="/Volumes/SV_BACKUP/suno/stateverge_vocal_v2"
mkdir -p "$ROOT"

python3 build_stateverge_v2_batch.py

echo ""
echo "✅ v2 batch initialized"
echo "   Root:     $ROOT"
echo "   Catalog:  stateverge_vocal_albums_v2.json"
echo "   Target:   5 albums × 20 = 100 songs"
echo ""
echo "Next:"
echo "  ./submit_stateverge_v2_100.sh      # bulk submit (no download)"
echo "  ./download_stateverge_v2_all.sh    # download after generation"
echo "  ./generate_stateverge_v2_album.sh <category>  # one album end-to-end"
