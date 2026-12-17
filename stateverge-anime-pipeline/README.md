# stateverge-anime-pipeline

Convert real **NYC driving footage** into **Makoto Shinkai–style anime driving
videos**, fully locally on Apple Silicon (M1 Max / MPS). No paid APIs, no cloud.

The pipeline watches a queue folder, extracts frames, stylizes each frame with
**ComfyUI (Flux Schnell + ControlNet Depth + ControlNet Lineart)**, interpolates
to 30 fps with **RIFE** (FFmpeg fallback), and re-encodes to **H.264**. It is
resumable, batchable, and crash-recoverable.

It is tuned to **preserve real geometry** — steel bridges, road lane markings,
skyline shape, building perspective — and to **avoid** anime characters, random
people, cat ears, and fantasy elements.

---

## Pipeline stages

```
animated_queue/*.mp4
      │  watcher.py          watch / batch / once / resume
      ▼
  extractor.py    FFmpeg → frames @ extract.fps        → animated_frames/<job>/
      ▼
  stylizer.py     ComfyUI (Flux + dual ControlNet)     → animated_stylized/<job>/
      ▼
  rife_runner.py  RIFE / ffmpeg minterpolate → 30 fps  → animated_rife/<job>/
      ▼
  assembler.py    FFmpeg H.264 encode (+cleanup)       → animated_output/<job>_anime.mp4
```

`logger.py` writes per-job JSON logs and a `state.json` used for resume.
`config.py` loads `config.yaml` + `.env` + CLI overrides. `comfy_client.py`
talks to the ComfyUI HTTP API.

---

## Requirements

System tools:

- **FFmpeg + ffprobe** — `brew install ffmpeg`
- **ComfyUI** running locally with Flux + ControlNet models (see below)
- **RIFE** (optional) — `rife-ncnn-vulkan` on PATH. Without it, the pipeline
  falls back to FFmpeg `minterpolate`.

Python: 3.11+ (3.14 supported). Installed via `install.sh` into `.venv`.

### ComfyUI models

Install these into your ComfyUI model folders (or via `extra_model_paths.yaml`,
e.g. on your NVMe at `/Volumes/SV_CACHE/comfyui_models/...`). The exact filenames
are configurable in `config.yaml` under `comfy.models`:

| Type            | Default filename                  | ComfyUI folder      |
|-----------------|-----------------------------------|---------------------|
| UNet (Flux)     | `flux1-schnell-fp8.safetensors`   | `models/unet`       |
| CLIP-L          | `clip_l.safetensors`              | `models/clip`       |
| T5-XXL          | `t5xxl_fp8_e4m3fn.safetensors`    | `models/clip`       |
| VAE             | `ae.safetensors`                  | `models/vae`        |
| ControlNet Depth| `flux-depth-controlnet.safetensors`| `models/controlnet`|
| ControlNet Line | `flux-canny-controlnet.safetensors`| `models/controlnet`|

Also install **comfyui_controlnet_aux** for the depth / lineart preprocessors:

```bash
cd ~/ComfyUI/custom_nodes
git clone https://github.com/Fannovel16/comfyui_controlnet_aux
pip install -r comfyui_controlnet_aux/requirements.txt --break-system-packages
```

> The bundled `workflows/flux_anime_controlnet.json` is a **template**. The most
> reliable path is to build/verify a working Flux + dual-ControlNet graph in the
> ComfyUI UI, export it with **Save (API Format)**, and drop it in `workflows/`.
> The stylizer patches nodes by their `_meta.title`, so keep the titles
> (`UNET_LOADER`, `POSITIVE`, `NEGATIVE`, `INPUT_IMAGE`, `CN_DEPTH_APPLY`, …) and
> everything else just works. The title→purpose map lives under `comfy.inject`.

---

## Install

```bash
cd stateverge-anime-pipeline
./install.sh
```

This creates `.venv`, installs requirements, copies `.env.example` → `.env`,
and creates the `animated_*` working folders under `/Volumes/SV_CACHE`.

---

## Download models

`download_models.sh` fetches the required ComfyUI models with `huggingface-cli`
(installing `huggingface_hub` into the venv if missing), creates the
`~/ComfyUI/models/{unet,clip,vae,controlnet,checkpoints}` folders, and verifies
each file.

```bash
chmod +x download_models.sh
./download_models.sh            # download (skips files that already exist)
./download_models.sh --dry-run  # print the plan, download nothing
./download_models.sh --force    # re-download even if files exist
```

Configurable via env vars:

| Var           | Default            | Purpose                                  |
|---------------|--------------------|------------------------------------------|
| `COMFYUI_DIR` | `~/ComfyUI`        | ComfyUI install dir (models go under it).|
| `HF_TOKEN`    | —                  | Token for gated repos (FLUX.1-schnell).  |
| `*_REPO`/`*_FILE` | see script     | Override any model's source repo/file.   |

What it downloads (into `$COMFYUI_DIR/models/<folder>/`):

| Model              | Source repo                          | → folder      |
|--------------------|--------------------------------------|---------------|
| `flux1-schnell.safetensors` | `black-forest-labs/FLUX.1-schnell` *(gated)* | `unet/` |
| `clip_l.safetensors`        | `comfyanonymous/flux_text_encoders`          | `clip/` |
| `t5xxl_fp8_e4m3fn.safetensors` | `comfyanonymous/flux_text_encoders`       | `clip/` |
| `ae.safetensors`            | `black-forest-labs/FLUX.1-schnell` *(gated)* | `vae/`  |
| `flux-depth-controlnet.safetensors`  | `XLabs-AI/flux-controlnet-collections` | `controlnet/` |
| `flux-canny-controlnet.safetensors`  | `XLabs-AI/flux-controlnet-collections` | `controlnet/` |

> **Gated models:** the FLUX.1-schnell UNet/VAE require a (free) HuggingFace
> account — accept the license on the repo page, then `huggingface-cli login`
> (or `export HF_TOKEN=...`). Ungated alternative: the all-in-one
> `Comfy-Org/flux1-schnell` `flux1-schnell-fp8.safetensors` → `models/checkpoints/`
> (loads via a single Load Checkpoint node instead of the split loaders).
>
> **XLabs ControlNets** use the `x-flux-comfyui` custom nodes + XLabs sampler.
> If you prefer the native `ControlNetApplyAdvanced` graph in the bundled
> workflow, override `CN_DEPTH_REPO/FILE` and `CN_LINE_REPO/FILE` with an
> InstantX / Shakker-Labs Flux Union ControlNet.

---

## Run

```bash
# Watch the queue forever (default). Drop .mp4 files into animated_queue/.
./run.sh

# Process everything currently in the queue, then exit.
./run.sh --batch

# Process a single file.
./run.sh --once /Volumes/SV_CACHE/animated_queue/williamsburg_bridge.mp4

# Resume interrupted jobs first, then watch.
./run.sh --resume --watch

# Plan only — show what would happen, produce nothing.
./run.sh --dry-run --batch

# Higher sample rate for smoother motion; force a full re-run.
./run.sh --batch --fps 8 --force
```

`run.sh` forwards all flags to `python -m src.watcher`.

---

## Configuration

Everything is in **`config.yaml`**. Precedence: **CLI flags > `.env` > `config.yaml`**.

Key knobs:

| Setting                        | Meaning                                              |
|--------------------------------|------------------------------------------------------|
| `extract.fps`                  | Source frames sampled per second (default `1`).      |
| `extract.long_edge`            | Downscale longest edge before stylize (`0` = off).   |
| `comfy.url`                    | ComfyUI server URL.                                  |
| `comfy.models.*`               | Model filenames injected into the workflow.          |
| `comfy.controlnet.*_strength`  | Depth / lineart strength (geometry preservation).    |
| `comfy.sampler.*`              | Steps, guidance, denoise, seed (fixed for coherence).|
| `prompt.positive/negative`     | NYC-tuned anime prompts.                             |
| `prompt.saturation/contrast`   | Post-stylize color grade.                            |
| `rife.mode`                    | `auto` \| `rife-ncnn-vulkan` \| `ffmpeg` \| `none`.  |
| `rife.target_fps`              | Output frame rate (default `30`).                    |
| `assemble.codec/crf/preset`    | H.264 encode settings.                               |
| `assemble.mux_audio`           | Carry the source audio track (default off).          |
| `runtime.cleanup_temp`         | Delete frame dirs after success.                     |

`.env` (copy from `.env.example`) can override root path, ComfyUI URL, fps,
target fps, RIFE mode/binary, workers, cleanup, and dry-run.

### A note on fps and motion

Extracting at **1 fps** and interpolating up to 30 fps asks RIFE to invent ~29
in-between frames per second, which can morph fast driving motion. For smooth
NYC driving output, raise `extract.fps` to **6–10** (`--fps 8`). Higher fps means
more ComfyUI frames to stylize (slower) but much cleaner motion.

---

## Output & logs

- Final videos: `animated_output/<clip>_anime.mp4`
- Per-job log: `animated_logs/<clip>.json` (source, frame count, per-stage
  durations, errors)
- Failed frames: `animated_logs/<clip>.failed_frames.txt`
- Pipeline log: `animated_logs/pipeline.log`
- Resume state: `animated_logs/state.json`
- Processed inputs are moved to `animated_queue/_done/`.

---

## Resume & crash recovery

Each stage records completion in `state.json` and writes idempotent outputs, so
re-running (or `--resume`) continues from the first incomplete stage. A crash
mid-job leaves the job `running`/`failed`; `--resume` re-runs it from where it
stopped. Per-frame ComfyUI failures are logged and skipped, not fatal.

---

## Concurrency

Videos are processed **sequentially**: ComfyUI inference is serialized by the
single MPS device, so running multiple stylization jobs in parallel only thrashes
the GPU. CPU-bound work (color grade, etc.) honors `runtime.workers`. Batch mode
walks the queue one clip at a time and is safe to interrupt.

---

## Project layout

```
stateverge-anime-pipeline/
├── config.yaml            # all settings
├── .env.example           # env overrides
├── requirements.txt
├── install.sh             # Apple Silicon installer
├── download_models.sh     # fetch ComfyUI Flux + ControlNet models
├── run.sh                 # launcher
├── workflows/
│   └── flux_anime_controlnet.json   # ComfyUI API-format template
└── src/
    ├── config.py          # yaml + env + CLI config
    ├── logger.py          # logging, job logs, state, progress/ETA
    ├── comfy_client.py    # ComfyUI HTTP API client
    ├── extractor.py       # FFmpeg frame extraction + probe
    ├── stylizer.py        # ComfyUI Flux + dual ControlNet stylization
    ├── rife_runner.py     # RIFE / ffmpeg interpolation
    ├── assembler.py       # H.264 encode + temp cleanup
    ├── pipeline.py        # per-video orchestration + resume
    └── watcher.py         # queue watch / batch / CLI entry
```

---

## Optimized scenes

Prompts and ControlNet strengths are tuned for: Williamsburg / Manhattan /
Brooklyn Bridges, the BQE, Manhattan Financial District, Midtown Manhattan,
Hoboken Waterfront, and the Jersey City skyline — preserving steel bridge
structures, lane markings, traffic flow, skyline geometry, and building
perspective.
