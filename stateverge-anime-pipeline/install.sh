#!/usr/bin/env bash
# stateverge-anime-pipeline installer for macOS Apple Silicon.
# Creates a venv, installs Python deps, checks system tools, and makes the
# SV_CACHE working directories.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

say() { printf "\033[1;36m==>\033[0m %s\n" "$*"; }
warn() { printf "\033[1;33m[warn]\033[0m %s\n" "$*"; }
die() { printf "\033[1;31m[error]\033[0m %s\n" "$*" >&2; exit 1; }

# --- platform check --------------------------------------------------------
if [[ "$(uname -s)" != "Darwin" ]]; then
  warn "This installer targets macOS. Continuing anyway."
fi
if [[ "$(uname -m)" != "arm64" ]]; then
  warn "Not arm64 (Apple Silicon). MPS acceleration may be unavailable."
fi

# --- python ----------------------------------------------------------------
PYTHON="${PYTHON:-python3}"
command -v "$PYTHON" >/dev/null 2>&1 || die "python3 not found. Install Python 3.11+."
PYV="$("$PYTHON" -c 'import sys;print("%d.%d"%sys.version_info[:2])')"
say "Using Python $PYV ($PYTHON)"

# --- system tools ----------------------------------------------------------
if command -v ffmpeg >/dev/null 2>&1; then
  say "ffmpeg: $(command -v ffmpeg)"
else
  warn "ffmpeg not found. Install it: brew install ffmpeg"
fi
if command -v rife-ncnn-vulkan >/dev/null 2>&1; then
  say "rife-ncnn-vulkan: $(command -v rife-ncnn-vulkan)"
else
  warn "rife-ncnn-vulkan not found. Pipeline will fall back to ffmpeg minterpolate."
fi

# --- venv + deps -----------------------------------------------------------
say "Creating virtual environment (.venv)"
"$PYTHON" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip wheel >/dev/null
say "Installing Python requirements"
python -m pip install -r requirements.txt

# --- env + dirs ------------------------------------------------------------
if [[ ! -f .env ]]; then
  cp .env.example .env
  say "Created .env from .env.example (edit paths if needed)."
fi

ROOT="${SV_ANIME_ROOT:-/Volumes/SV_CACHE}"
say "Creating working directories under $ROOT"
for d in animated_queue animated_frames animated_stylized animated_rife animated_output animated_logs; do
  mkdir -p "$ROOT/$d"
done

cat <<EOF

$(say "Install complete.")
Next:
  1. Make sure ComfyUI is running with Flux + ControlNet models installed.
  2. Drop .mp4 files into: $ROOT/animated_queue
  3. Run: ./run.sh            (watch mode)
     or:  ./run.sh --batch    (process queue once)
     or:  ./run.sh --dry-run --batch
EOF
