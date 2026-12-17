#!/bin/bash
# Generate all 4 style folders: classical → hymn → folk → jazz
set -euo pipefail
cd "$(dirname "$0")"
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$HOME/Library/Caches/ms-playwright}"

for style in classical hymn folk jazz; do
  echo ""
  echo "========== $style =========="
  ./generate_public_domain_classic.sh "$style"
done

echo ""
echo "All 4 styles complete."
