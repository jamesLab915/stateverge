#!/usr/bin/env bash
# download_models.sh — fetch the ComfyUI models required by
# stateverge-anime-pipeline (Flux Schnell + dual ControlNet), on macOS
# Apple Silicon.
#
# Usage:
#   chmod +x download_models.sh
#   ./download_models.sh            # download everything (skips existing files)
#   ./download_models.sh --force    # re-download even if files already exist
#   ./download_models.sh --dry-run  # print the plan; download nothing
#
# Configurable env vars (override defaults):
#   COMFYUI_DIR   ComfyUI install dir          (default: ~/ComfyUI)
#   HF_TOKEN      HuggingFace token for gated repos (FLUX.1-schnell)
#   *_REPO / *_FILE  per-model overrides (see the MODEL TABLE below)
#
# Files are placed under $COMFYUI_DIR/models/<subdir>/ to match the filenames
# referenced in config.yaml (comfy.models). The pipeline workflow uses the
# split loaders (UNETLoader / DualCLIPLoader / VAELoader), so the diffusion
# model, text encoders, and VAE are downloaded separately.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

# --- colors / helpers ------------------------------------------------------
say()  { printf "\033[1;36m==>\033[0m %s\n" "$*"; }
ok()   { printf "\033[1;32m[ ok ]\033[0m %s\n" "$*"; }
warn() { printf "\033[1;33m[warn]\033[0m %s\n" "$*"; }
err()  { printf "\033[1;31m[fail]\033[0m %s\n" "$*" >&2; }

# --- args ------------------------------------------------------------------
FORCE=0
DRY=0
for arg in "$@"; do
  case "$arg" in
    --force)   FORCE=1 ;;
    --dry-run) DRY=1 ;;
    -h|--help)
      sed -n '2,22p' "$0"; exit 0 ;;
    *) err "unknown argument: $arg"; exit 2 ;;
  esac
done

COMFYUI_DIR="${COMFYUI_DIR:-$HOME/ComfyUI}"
MODELS_ROOT="$COMFYUI_DIR/models"

# --- model folders (created automatically) ---------------------------------
#   checkpoints/  all-in-one checkpoints (not used by default workflow)
#   unet/         Flux diffusion model (UNETLoader)
#   clip/         CLIP-L + T5 text encoders (DualCLIPLoader)
#   vae/          Flux autoencoder ae.safetensors (VAELoader)
#   controlnet/   ControlNet Depth + Lineart/Canny models
SUBDIRS="checkpoints controlnet vae clip unet"

# --- MODEL TABLE -----------------------------------------------------------
# Each model: REPO | REMOTE_FILE | SUBDIR | LOCAL_NAME | GATED(0/1)
# Overridable via env (e.g. UNET_REPO, UNET_FILE).
UNET_REPO="${UNET_REPO:-black-forest-labs/FLUX.1-schnell}"   # gated: needs HF login
UNET_FILE="${UNET_FILE:-flux1-schnell.safetensors}"

CLIPL_REPO="${CLIPL_REPO:-comfyanonymous/flux_text_encoders}"
CLIPL_FILE="${CLIPL_FILE:-clip_l.safetensors}"

T5_REPO="${T5_REPO:-comfyanonymous/flux_text_encoders}"
T5_FILE="${T5_FILE:-t5xxl_fp8_e4m3fn.safetensors}"

VAE_REPO="${VAE_REPO:-black-forest-labs/FLUX.1-schnell}"      # gated: needs HF login
VAE_FILE="${VAE_FILE:-ae.safetensors}"

# XLabs v3 ControlNets are the well-known Flux depth/lineart(canny) models.
# NOTE: XLabs ControlNets use the x-flux-comfyui custom nodes + XLabs sampler.
# For the native ControlNetApplyAdvanced graph, swap these for an InstantX /
# Shakker-Labs Flux Union ControlNet via *_REPO / *_FILE env overrides.
CN_DEPTH_REPO="${CN_DEPTH_REPO:-XLabs-AI/flux-controlnet-collections}"
CN_DEPTH_FILE="${CN_DEPTH_FILE:-flux-depth-controlnet-v3.safetensors}"

CN_LINE_REPO="${CN_LINE_REPO:-XLabs-AI/flux-controlnet-collections}"
CN_LINE_FILE="${CN_LINE_FILE:-flux-canny-controlnet-v3.safetensors}"

# Local names must match config.yaml > comfy.models.
LOCAL_UNET="flux1-schnell.safetensors"
LOCAL_CLIPL="clip_l.safetensors"
LOCAL_T5="t5xxl_fp8_e4m3fn.safetensors"
LOCAL_VAE="ae.safetensors"
LOCAL_CN_DEPTH="flux-depth-controlnet.safetensors"
LOCAL_CN_LINE="flux-canny-controlnet.safetensors"

# --- results tracking (Bash 3.2: indexed arrays only) ----------------------
RES_NAME=()
RES_STATE=()

# --- huggingface-cli bootstrap --------------------------------------------
HF=""
ensure_hf() {
  if command -v huggingface-cli >/dev/null 2>&1; then
    HF="huggingface-cli"; return
  fi
  if command -v hf >/dev/null 2>&1; then
    HF="hf"; return
  fi
  # Not found: install huggingface_hub into the project venv (or current env).
  warn "huggingface-cli not found; installing huggingface_hub..."
  if [[ -d "$HERE/.venv" ]]; then
    # shellcheck disable=SC1091
    source "$HERE/.venv/bin/activate"
  fi
  python3 -m pip install -U "huggingface_hub[cli]" >/dev/null
  if command -v huggingface-cli >/dev/null 2>&1; then
    HF="huggingface-cli"
  else
    HF="python3 -m huggingface_hub.commands.huggingface_cli"
  fi
}

# fetch <repo> <remote_file> <subdir> <local_name> <gated>
fetch() {
  local repo="$1" rfile="$2" sub="$3" lname="$4" gated="$5"
  local dest_dir="$MODELS_ROOT/$sub" dest="$MODELS_ROOT/$sub/$4"
  local base; base="$(basename "$rfile")"

  if [[ "$DRY" -eq 1 ]]; then
    printf "  %-26s -> %s\n" "$repo/$rfile" "$dest"
    [[ "$gated" -eq 1 ]] && printf "      %s\n" "(gated repo: requires 'huggingface-cli login')"
    RES_NAME+=("$lname"); RES_STATE+=("PLAN")
    return
  fi

  mkdir -p "$dest_dir"
  if [[ -f "$dest" && "$FORCE" -eq 0 ]]; then
    ok "exists, skipping: $dest"
    RES_NAME+=("$lname"); RES_STATE+=("EXISTS")
    return
  fi

  say "downloading $repo :: $rfile"
  local token_args=()
  [[ -n "${HF_TOKEN:-}" ]] && token_args=(--token "$HF_TOKEN")

  if $HF download "$repo" "$rfile" --local-dir "$dest_dir" "${token_args[@]}" 2>/tmp/hf_dl.err; then
    # Move/rename into the canonical local name if needed.
    if [[ "$base" != "$lname" && -f "$dest_dir/$base" ]]; then
      mv -f "$dest_dir/$base" "$dest"
    fi
    if [[ -s "$dest" ]]; then
      ok "saved: $dest"
      RES_NAME+=("$lname"); RES_STATE+=("OK")
    else
      err "download reported success but file is missing/empty: $dest"
      RES_NAME+=("$lname"); RES_STATE+=("FAILED")
    fi
  else
    err "download failed for $repo/$rfile"
    sed 's/^/      /' /tmp/hf_dl.err | tail -n 4 || true
    if [[ "$gated" -eq 1 ]]; then
      warn "This is a gated repo. Accept the license at https://huggingface.co/$repo"
      warn "then run:  huggingface-cli login   (or export HF_TOKEN=...)"
    fi
    RES_NAME+=("$lname"); RES_STATE+=("FAILED")
  fi
}

# --- run -------------------------------------------------------------------
say "ComfyUI dir : $COMFYUI_DIR"
say "models root : $MODELS_ROOT"
[[ "$FORCE" -eq 1 ]] && warn "--force: existing files will be overwritten"
[[ "$DRY"  -eq 1 ]] && warn "--dry-run: no folders created, nothing downloaded"

if [[ "$DRY" -eq 0 ]]; then
  for d in $SUBDIRS; do mkdir -p "$MODELS_ROOT/$d"; done
  ensure_hf
  say "using: $HF"
else
  say "would create folders: $SUBDIRS (under $MODELS_ROOT)"
fi

echo
say "Flux Schnell diffusion model (UNETLoader)"
fetch "$UNET_REPO"     "$UNET_FILE"     "unet"       "$LOCAL_UNET"     1
say "Flux text encoders (DualCLIPLoader)"
fetch "$CLIPL_REPO"    "$CLIPL_FILE"    "clip"       "$LOCAL_CLIPL"    0
fetch "$T5_REPO"       "$T5_FILE"       "clip"       "$LOCAL_T5"       0
say "Flux VAE (VAELoader)"
fetch "$VAE_REPO"      "$VAE_FILE"      "vae"        "$LOCAL_VAE"      1
say "ControlNet Depth"
fetch "$CN_DEPTH_REPO" "$CN_DEPTH_FILE" "controlnet" "$LOCAL_CN_DEPTH" 0
say "ControlNet Lineart / Canny"
fetch "$CN_LINE_REPO"  "$CN_LINE_FILE"  "controlnet" "$LOCAL_CN_LINE"  0

# --- summary ---------------------------------------------------------------
echo
say "Summary"
i=0
missing=0
while [[ $i -lt ${#RES_NAME[@]} ]]; do
  printf "  %-34s %s\n" "${RES_NAME[$i]}" "${RES_STATE[$i]}"
  [[ "${RES_STATE[$i]}" == "FAILED" ]] && missing=1
  i=$((i+1))
done

echo
if [[ "$DRY" -eq 1 ]]; then
  say "Dry-run complete. Re-run without --dry-run to download."
  exit 0
fi

cat <<EOF

$(say "Next steps")
  1. Install comfyui_controlnet_aux for the depth/lineart preprocessors:
       cd "$COMFYUI_DIR/custom_nodes" && \\
       git clone https://github.com/Fannovel16/comfyui_controlnet_aux && \\
       pip install -r comfyui_controlnet_aux/requirements.txt --break-system-packages
  2. (If using XLabs ControlNets) also install x-flux-comfyui custom nodes:
       cd "$COMFYUI_DIR/custom_nodes" && git clone https://github.com/XLabs-AI/x-flux-comfyui
     and verify/adjust workflows/flux_anime_controlnet.json accordingly.
  3. Start ComfyUI:
       cd "$COMFYUI_DIR" && python3 main.py --force-fp16
  4. Run the pipeline:
       ./run.sh --batch
EOF

if [[ "$missing" -eq 1 ]]; then
  echo
  warn "Some models failed (likely gated). FLUX.1-schnell unet/vae require a"
  warn "HuggingFace account: accept the license, then 'huggingface-cli login'."
  warn "Alternatively use the ungated all-in-one checkpoint:"
  warn "  https://huggingface.co/Comfy-Org/flux1-schnell (flux1-schnell-fp8.safetensors -> models/checkpoints)"
  exit 1
fi
ok "All models present."
